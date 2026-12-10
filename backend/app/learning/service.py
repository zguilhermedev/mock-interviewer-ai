"""Aprendizado depois da entrevista: os erros das análises viram regras (Erro), ocorrências e cartões de revisão.

Roda em segundo plano quando a sessão termina. Um LLM barato agrupa os erros por regra; se ele falhar, o
agrupamento cai para texto idêntico e o cartão sai do mesmo jeito.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from langchain_core.messages import HumanMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.interview.prompts import Prompts
from app.learning.rules import (
    LIMITE_REGRA,
    ErroColetado,
    RegraExistente,
    casar_sem_llm,
    coletar_erros,
    conteudo_cartao,
    escolher_para_cartao,
    normalizar,
)
from app.learning.schemas import Consolidacao
from app.llm import LLM
from app.models import Cartao, Erro, Ocorrencia, Turno

log = logging.getLogger(__name__)
MAX_REGRAS_NO_PROMPT = 150


def hoje(settings: Settings) -> date:
    return datetime.now(ZoneInfo(settings.timezone)).date()


class LearningService:
    def __init__(self, llm: LLM, prompts: Prompts, sm: async_sessionmaker[AsyncSession], settings: Settings) -> None:
        self._llm, self._prompts, self._sm, self._s = llm, prompts, sm, settings
        self._tarefas: set[asyncio.Task[None]] = set()

    def agendar(self, sessao_id: int) -> None:
        """Chamado no fim da sessão; não bloqueia a entrega da avaliação."""
        tarefa = asyncio.create_task(self._seguro(sessao_id))
        self._tarefas.add(tarefa)
        tarefa.add_done_callback(self._tarefas.discard)

    async def _seguro(self, sessao_id: int) -> None:
        try:
            criados = await self.consolidar(sessao_id)
            log.info("Sessão %s: %s cartões de inglês criados ou reativados", sessao_id, criados)
        except Exception:  # noqa: BLE001
            log.exception("Falha ao consolidar os erros da sessão %s", sessao_id)

    async def _agrupar(self, erros: list[ErroColetado], existentes: list[RegraExistente],
                       sessao_id: int) -> list[tuple[int | None, str]]:
        ids = {r.id for r in existentes}
        try:
            pedido = {
                "regras_existentes": [{"id": r.id, "tipo": r.tipo, "regra": r.regra} for r in existentes],
                "erros_novos": [{"indice": i, "tipo": e.tipo, "trecho": e.trecho, "correcao": e.correcao,
                                 "explicacao": e.explicacao} for i, e in enumerate(erros)],
            }
            out = await self._llm.structured(
                papel="consolidar", system=self._prompts.render("consolidar"), schema=Consolidacao,
                history=[HumanMessage(content=json.dumps(pedido, ensure_ascii=False, indent=1))],
                sessao_id=sessao_id, allow_when_blocked=True)
            por_indice = {a.indice: a for a in out.itens}
            saida: list[tuple[int | None, str]] = []
            for i, e in enumerate(erros):
                a = por_indice.get(i)
                if a is None:
                    saida.append(casar_sem_llm([e], existentes)[0])
                else:
                    existente = a.erro_existente_id if a.erro_existente_id in ids else None
                    saida.append((existente, (a.regra or e.explicacao or e.correcao)[:LIMITE_REGRA]))
            return saida
        except Exception:  # noqa: BLE001
            log.exception("Consolidação por LLM falhou; agrupando por texto idêntico")
            return casar_sem_llm(erros, existentes)

    async def consolidar(self, sessao_id: int) -> int:
        """Grava erros, ocorrências e cartões da sessão. Devolve quantos cartões foram criados ou reativados."""
        dia = hoje(self._s)
        async with self._sm() as db:
            turnos = (await db.scalars(select(Turno).where(
                Turno.sessao_id == sessao_id, Turno.falante == "candidato").order_by(Turno.ordem))).all()
            erros = coletar_erros((t.id, t.analise) for t in turnos)
            if not erros:
                return 0
            ativos = (await db.scalars(select(Erro).order_by(Erro.ultima.desc(), Erro.id.desc())
                                       .limit(MAX_REGRAS_NO_PROMPT))).all()
            existentes = [RegraExistente(id=e.id, tipo=e.tipo, regra=e.regra, vezes=e.vezes) for e in ativos]

        grupos = await self._agrupar(erros, existentes, sessao_id)

        async with self._sm() as db:
            regra_de: dict[str, Erro] = {}  # chave da regra nesta sessão -> Erro
            candidatos: list[tuple[str, bool]] = []
            for e, (existente_id, regra) in zip(erros, grupos, strict=True):
                chave = f"id:{existente_id}" if existente_id else f"nova:{normalizar(e.tipo)}|{normalizar(regra)}"
                erro = regra_de.get(chave)
                if erro is None and existente_id:
                    erro = await db.get(Erro, existente_id)
                if erro is None:
                    erro = Erro(tipo=e.tipo[:40], regra=regra, exemplo_errado=e.trecho, exemplo_certo=e.correcao,
                                vezes=0, primeira=dia, ultima=dia, status="ativo")
                    db.add(erro)
                    await db.flush()
                if chave not in regra_de:
                    # Conta uma vez por sessão; a frase mais recente vira o exemplo do cartão.
                    reincidente = erro.vezes >= 1
                    erro.vezes += 1
                    erro.ultima = dia
                    erro.exemplo_errado, erro.exemplo_certo = e.trecho, e.correcao
                    if erro.status == "dominado":
                        erro.status = "reincidente"
                    regra_de[chave] = erro
                    candidatos.append((chave, reincidente))
                db.add(Ocorrencia(erro_id=erro.id, turno_id=e.turno_id, trecho=e.trecho))

            criados = 0
            for chave in escolher_para_cartao(candidatos):
                erro = regra_de[chave]
                cartao = await db.scalar(select(Cartao).where(Cartao.erro_id == erro.id, Cartao.tipo == "ingles"))
                campos = conteudo_cartao(erro.tipo, erro.regra, erro.exemplo_errado, erro.exemplo_certo)
                if cartao is None:
                    db.add(Cartao(**campos, fonte=f"entrevista {sessao_id}", criado=dia, caixa=1, proxima=dia,
                                  erros=0, suspenso=False, erro_id=erro.id))
                else:
                    # Errou de novo numa entrevista: o cartão volta para a caixa 1, com a frase nova.
                    cartao.pergunta, cartao.modelo, cartao.pontos = campos["pergunta"], campos["modelo"], campos["pontos"]
                    cartao.caixa, cartao.proxima, cartao.suspenso = 1, min(cartao.proxima, dia + timedelta(days=1)), False
                    cartao.fonte = f"entrevista {sessao_id}"
                criados += 1
            await db.commit()
        return criados
