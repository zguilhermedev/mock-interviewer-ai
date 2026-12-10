"""Trilho de análise: cada resposta é analisada em paralelo (modelo rápido), sem atrasar a persona.

O resultado fica em turno.analise e alimenta a avaliação final.
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any

from langchain_core.messages import HumanMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.interview.prompts import Prompts
from app.interview.schemas import AnaliseResposta
from app.llm import LLM
from app.models import Turno

log = logging.getLogger(__name__)


def fluencia_do_turno(t: Turno) -> dict[str, Any] | None:
    """Métricas medidas no áudio da resposta; None quando a resposta foi digitada."""
    if t.duracao_s is None:
        return None
    return {"duracao_s": round(t.duracao_s, 1), "palavras_por_minuto": t.palavras_por_minuto,
            "pausas_longas": t.pausas_longas, "fillers_por_minuto": t.fillers_por_minuto}


async def analisar_resposta(llm: LLM, prompts: Prompts, *, pergunta: str, resposta: str, nivel_alvo: str,
                            sessao_id: int | None = None) -> AnaliseResposta:
    """Uma chamada de análise de inglês. É o mesmo código que a entrevista e os evals usam."""
    return await llm.structured(
        papel="analise", system=prompts.render("analise", nivel_alvo=nivel_alvo),
        history=[HumanMessage(content=f"INTERVIEWER QUESTION:\n{pergunta}\n\nCANDIDATE ANSWER "
                                      f"(transcribed speech or typed text):\n{resposta}")],
        schema=AnaliseResposta, sessao_id=sessao_id, allow_when_blocked=True)


class AnalysisRunner:
    def __init__(self, llm: LLM, prompts: Prompts, sm: async_sessionmaker[AsyncSession]) -> None:
        self._llm = llm
        self._prompts = prompts
        self._sm = sm
        self._tasks: dict[int, set[asyncio.Task[None]]] = defaultdict(set)

    def schedule(self, *, sessao_id: int, turno_id: int, pergunta: str, resposta: str, nivel_alvo: str) -> None:
        task = asyncio.create_task(self._run(sessao_id, turno_id, pergunta, resposta, nivel_alvo))
        pendentes = self._tasks[sessao_id]
        pendentes.add(task)
        task.add_done_callback(pendentes.discard)

    async def _run(self, sessao_id: int, turno_id: int, pergunta: str, resposta: str, nivel_alvo: str) -> None:
        try:
            analise = await analisar_resposta(self._llm, self._prompts, pergunta=pergunta, resposta=resposta,
                                              nivel_alvo=nivel_alvo, sessao_id=sessao_id)
            async with self._sm() as db:
                turno = await db.get(Turno, turno_id)
                if turno is not None:
                    turno.analise = analise.model_dump()
                    await db.commit()
        except Exception:  # noqa: BLE001 - a entrevista segue mesmo sem a análise de uma resposta
            log.exception("Falha ao analisar o turno %s da sessão %s", turno_id, sessao_id)

    async def collect(self, sessao_id: int, timeout_s: float = 60.0) -> list[dict[str, Any]]:
        """Espera as análises pendentes da sessão (até `timeout_s`) e devolve todas, na ordem das respostas."""
        pendentes = list(self._tasks.get(sessao_id, ()))
        if pendentes:
            await asyncio.wait(pendentes, timeout=timeout_s)
        async with self._sm() as db:
            turnos = (await db.scalars(
                select(Turno).where(Turno.sessao_id == sessao_id, Turno.falante == "candidato").order_by(Turno.ordem)
            )).all()
        return [{"resposta_n": i + 1, "analise": t.analise, "fluencia": fluencia_do_turno(t)} for i, t in enumerate(turnos)]
