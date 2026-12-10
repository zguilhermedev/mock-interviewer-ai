"""Casos de uso da entrevista: começar, responder, encerrar. Faz a ponte entre a API, o grafo e o banco.

Com `on_token`, o grafo roda em streaming e cada pedaço de texto da persona sai na hora (para o TTS falar
frase a frase); sem ele, o grafo roda inteiro e devolve as falas prontas.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from langchain_core.messages import AIMessageChunk
from langgraph.types import Command
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.budget.guard import can_start_session, persona_model
from app.config import Settings
from app.interview.analysis import AnalysisRunner
from app.interview.graph import PERSONA_NODES, is_end_command
from app.interview.report import parse_header
from app.llm import BudgetExceededError
from app.models import Avaliacao, Perfil, Processo, Sessao, Turno
from app.usage import UsageRecorder
from app.voice.pipeline import RespostaFalada

log = logging.getLogger(__name__)
PERSONA_POR_ETAPA = {"rh": "emma", "tecnica": "david", "final": "david"}
MAX_CONTEXTO = 14_000
OnToken = Callable[[str], Awaitable[None]]


class SessionNotFoundError(LookupError):
    pass


class SessionClosedError(RuntimeError):
    pass


@dataclass
class TurnResult:
    sessao_id: int
    persona: str = "david"
    mensagens: list[dict[str, str]] = field(default_factory=list)
    encerrada: bool = False
    avaliacao_md: str | None = None


def build_context(perfil: Perfil | None, processo: Processo | None) -> str:
    partes = []
    if perfil is not None:
        partes.append(f"CANDIDATE PROFILE (Portuguese notes from the candidate's own prep):\n{perfil.perfil_md}")
    else:
        partes.append("CANDIDATE PROFILE: not imported yet. Ask general questions for the target role.")
    if processo is not None:
        cab = " · ".join(x for x in (processo.empresa, processo.cargo, processo.nivel) if x)
        partes.append(f"HIRING PROCESS: {cab}\nJOB DESCRIPTION:\n{processo.jd or '(none)'}")
    return "\n\n".join(partes)[:MAX_CONTEXTO]


def chunk_text(chunk: Any) -> str:
    """Texto de um pedaço de mensagem em streaming (OpenAI manda str; Anthropic, blocos)."""
    conteudo = getattr(chunk, "content", "")
    if isinstance(conteudo, str):
        return conteudo
    return "".join(b.get("text", "") for b in conteudo if isinstance(b, dict) and b.get("type") == "text")


class InterviewService:
    def __init__(self, graph: Any, sm: async_sessionmaker[AsyncSession], usage: UsageRecorder,
                 analysis: AnalysisRunner, settings: Settings,
                 on_session_end: Callable[[int], None] | None = None) -> None:
        self._graph = graph
        self._sm = sm
        self._usage = usage
        self._analysis = analysis
        self._s = settings
        self._on_session_end = on_session_end

    @staticmethod
    def _config(sessao: Sessao) -> dict:
        return {"configurable": {"thread_id": sessao.thread_id}, "metadata": {"sessao_id": sessao.id}}

    async def _run(self, entrada: Any, config: dict, on_token: OnToken | None) -> None:
        if on_token is None:
            await self._graph.ainvoke(entrada, config)
            return
        async for chunk, meta in self._graph.astream(entrada, config, stream_mode="messages"):
            if meta.get("langgraph_node") in PERSONA_NODES and isinstance(chunk, AIMessageChunk):
                if texto := chunk_text(chunk):
                    await on_token(texto)

    async def start(self, etapa: str, processo_id: int | None = None, max_temas: int = 5,
                    on_token: OnToken | None = None) -> TurnResult:
        sessao_id, estado = await self.create(etapa, processo_id, max_temas)
        return await self.begin(sessao_id, estado, on_token)

    async def create(self, etapa: str, processo_id: int | None = None, max_temas: int = 5) -> tuple[int, dict]:
        """Cria a sessão e o estado inicial do grafo, sem chamar o LLM (o WebSocket já sabe o id antes da fala)."""
        status = await self._usage.status()
        if not can_start_session(status):
            raise BudgetExceededError(
                f"Teto mensal atingido (US$ {status.spent:.2f} de US$ {status.limit:.2f}). Novas sessões voltam "
                f"no próximo mês ou com MONTHLY_BUDGET_USD maior.")
        async with self._sm() as db:
            perfil = await db.scalar(select(Perfil).order_by(Perfil.id).limit(1))
            processo = await db.get(Processo, processo_id) if processo_id else None
            sessao = Sessao(tipo="entrevista", etapa=etapa, persona=PERSONA_POR_ETAPA[etapa], processo_id=processo_id,
                            thread_id=uuid.uuid4().hex,
                            modelo_persona=persona_model(status, self._s.model_persona, self._s.model_rapido))
            db.add(sessao)
            await db.commit()
            estado = {
                "sessao_id": sessao.id, "etapa": etapa, "persona": sessao.persona,
                "nome": perfil.nome if perfil else "there",
                "cargo_alvo": (processo.cargo if processo and processo.cargo else (perfil.cargo_alvo if perfil else ""))
                or "",
                "nivel_alvo": (processo.nivel if processo and processo.nivel else (perfil.nivel_alvo if perfil else ""))
                or "",
                "contexto": build_context(perfil, processo), "max_temas": max_temas, "mensagens": [],
            }
        return sessao.id, estado

    async def begin(self, sessao_id: int, estado: dict, on_token: OnToken | None = None) -> TurnResult:
        """Roda o grafo até a primeira pergunta (plano + abertura da persona)."""
        async with self._sm() as db:
            sessao = await db.get(Sessao, sessao_id)
            if sessao is None:
                raise SessionNotFoundError(sessao_id)
        try:
            await self._run(estado, self._config(sessao), on_token)
        except Exception:
            await self._mark(sessao_id, "erro")
            raise
        return await self._sync(sessao_id)

    async def answer(self, sessao_id: int, texto: str, on_token: OnToken | None = None,
                     falada: RespostaFalada | None = None) -> TurnResult:
        turno_id: int | None = None
        async with self._sm() as db:
            sessao = await db.get(Sessao, sessao_id)
            if sessao is None:
                raise SessionNotFoundError(sessao_id)
            if sessao.status != "ativa":
                raise SessionClosedError(f"Sessão {sessao_id} está {sessao.status}.")
            if not is_end_command(texto):
                ordem = await db.scalar(select(func.count()).select_from(Turno).where(Turno.sessao_id == sessao_id))
                pergunta = await db.scalar(
                    select(Turno.texto).where(Turno.sessao_id == sessao_id, Turno.falante == "entrevistador")
                    .order_by(Turno.ordem.desc()).limit(1))
                turno = Turno(sessao_id=sessao_id, ordem=int(ordem or 0), falante="candidato", texto=texto.strip())
                if falada is not None:
                    turno.audio_path = falada.audio_path
                    turno.duracao_s = falada.transcript.duration_s
                    turno.palavras_por_minuto = falada.fluency.words_per_minute
                    turno.pausas_longas = falada.fluency.long_pauses
                    turno.fillers_por_minuto = falada.fluency.fillers_per_minute
                db.add(turno)
                await db.commit()
                turno_id = turno.id
                estado = await self._graph.aget_state(self._config(sessao))
                self._analysis.schedule(sessao_id=sessao_id, turno_id=turno.id, pergunta=pergunta or "",
                                        resposta=turno.texto, nivel_alvo=estado.values.get("nivel_alvo", ""))
        try:
            await self._run(Command(resume=texto), self._config(sessao), on_token)
        except Exception:
            # Uma falha no meio do grafo encerra a sessão com status "erro"; a próxima começa limpa.
            log.exception("Falha no grafo da sessão %s (turno %s)", sessao_id, turno_id)
            await self._mark(sessao_id, "erro")
            raise
        return await self._sync(sessao_id)

    async def end(self, sessao_id: int, on_token: OnToken | None = None) -> TurnResult:
        return await self.answer(sessao_id, "end interview", on_token=on_token)

    async def cancel(self, sessao_id: int) -> str:
        """Encerra sem avaliação e sem cartões: nenhuma chamada ao LLM. Devolve o status final da sessão.

        As respostas e as análises já feitas ficam salvas. Uma sessão já encerrada continua como está.
        """
        async with self._sm() as db:
            sessao = await db.get(Sessao, sessao_id)
            if sessao is None:
                raise SessionNotFoundError(sessao_id)
            if sessao.status == "ativa":
                sessao.status = "cancelada"
                sessao.encerrada_em = datetime.now(UTC)
                await db.commit()
            return sessao.status

    async def _sync(self, sessao_id: int) -> TurnResult:
        """Grava no banco as falas novas do grafo e, se o grafo terminou, a avaliação."""
        async with self._sm() as db:
            sessao = await db.get(Sessao, sessao_id)
            assert sessao is not None
            snap = await self._graph.aget_state(self._config(sessao))
            mensagens: list[dict[str, str]] = snap.values.get("mensagens", [])
            gravadas = int(await db.scalar(
                select(func.count()).select_from(Turno).where(Turno.sessao_id == sessao_id)) or 0)
            novas = mensagens[gravadas:]
            for i, m in enumerate(novas):
                db.add(Turno(sessao_id=sessao_id, ordem=gravadas + i, falante=m["papel"], texto=m["texto"]))
            resultado = TurnResult(sessao_id=sessao_id, persona=sessao.persona or "david", mensagens=novas)
            terminou = not snap.next
            if terminou:
                md = snap.values.get("avaliacao_md") or ""
                cab = parse_header(md)
                db.add(Avaliacao(sessao_id=sessao_id, veredito=cab.veredito, nota_geral=cab.nota_geral,
                                 nivel_demonstrado=cab.nivel_demonstrado, relatorio_md=md))
                sessao.status = "encerrada"
                sessao.encerrada_em = datetime.now(UTC)
                resultado.encerrada, resultado.avaliacao_md = True, md
            await db.commit()
        if terminou and self._on_session_end is not None:
            self._on_session_end(sessao_id)
        return resultado

    async def _mark(self, sessao_id: int, status: str) -> None:
        async with self._sm() as db:
            sessao = await db.get(Sessao, sessao_id)
            if sessao is not None:
                sessao.status = status
                await db.commit()
