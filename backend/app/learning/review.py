"""Revisão espaçada pela API: fila do dia, exercício, correção (LLM ou nota manual) e desfazer."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import HumanMessage
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.config import Settings
from app.interview.prompts import Prompts
from app.learning.schemas import Correcao, Variante
from app.learning.service import hoje
from app.llm import LLM
from app.models import Cartao, Erro, Revisao
from app.srs import INTERVALOS, EstadoCartao, Nota, RegistroRevisao, avaliar, desfazer, montar_fila

log = logging.getLogger(__name__)
CAIXA_VARIANTE = 3  # da caixa 3 em diante, o cartão de inglês pede uma frase nova com o mesmo erro


class CardNotFoundError(LookupError):
    pass


@dataclass
class Exercicio:
    cartao_id: int
    tipo: str
    tema: str
    enunciado: str
    variante: bool
    esperado: str | None  # só para conferir depois; a tela não mostra antes da resposta
    caixa: int
    dificil: bool


def estado_de(c: Cartao) -> EstadoCartao:
    return EstadoCartao(
        caixa=c.caixa, proxima=c.proxima, erros=c.erros, suspenso=c.suspenso,
        historico=[RegistroRevisao(data=r.data, nota=r.nota, caixa_antes=r.caixa_antes,  # type: ignore[arg-type]
                                   proxima_antes=r.proxima_antes) for r in c.revisoes])


class ReviewService:
    def __init__(self, llm: LLM, prompts: Prompts, sm: async_sessionmaker[AsyncSession], settings: Settings) -> None:
        self._llm, self._prompts, self._sm, self._s = llm, prompts, sm, settings

    async def _todos(self, db: AsyncSession) -> list[Cartao]:
        return list((await db.scalars(
            select(Cartao).options(selectinload(Cartao.revisoes)).order_by(Cartao.criado, Cartao.id))).all())

    async def fila(self, n: int = 12, novos: int = 4) -> list[Cartao]:
        async with self._sm() as db:
            cartoes = await self._todos(db)
        return montar_fila(((c, estado_de(c)) for c in cartoes), hoje(self._s), n=n, novos=novos)

    async def resumo(self) -> dict[str, Any]:
        dia = hoje(self._s)
        async with self._sm() as db:
            cartoes = await self._todos(db)
            top = (await db.scalars(select(Erro).where(Erro.status != "dominado")
                                    .order_by(Erro.vezes.desc(), Erro.ultima.desc()).limit(8))).all()
            revisados_hoje = await db.scalar(select(func.count()).select_from(Revisao).where(Revisao.data == dia))
        estados = [(c, estado_de(c)) for c in cartoes]
        return {
            "na_fila_hoje": len(montar_fila(estados, dia, n=999, novos=999)),
            "vencidos": sum(1 for _, e in estados if e.estudado and not e.suspenso and e.proxima <= dia),
            "nunca_estudados": sum(1 for _, e in estados if not e.estudado and not e.suspenso),
            "revisados_hoje": int(revisados_hoje or 0),
            "total": {"qa": sum(1 for c in cartoes if c.tipo == "qa"),
                      "ingles": sum(1 for c in cartoes if c.tipo == "ingles")},
            "erros_frequentes": [{"id": e.id, "tipo": e.tipo, "regra": e.regra, "vezes": e.vezes,
                                  "exemplo_errado": e.exemplo_errado, "exemplo_certo": e.exemplo_certo,
                                  "status": e.status} for e in top],
        }

    async def _cartao(self, db: AsyncSession, cartao_id: int) -> Cartao:
        c = await db.scalar(select(Cartao).where(Cartao.id == cartao_id).options(selectinload(Cartao.revisoes)))
        if c is None:
            raise CardNotFoundError(cartao_id)
        return c

    async def exercicio(self, cartao_id: int) -> Exercicio:
        async with self._sm() as db:
            c = await self._cartao(db, cartao_id)
        e = estado_de(c)
        if c.tipo == "ingles" and c.caixa >= CAIXA_VARIANTE:
            try:
                v = await self._llm.structured(
                    papel="revisao", system=self._prompts.render("variante"), schema=Variante,
                    history=[HumanMessage(content=json.dumps(
                        {"regra": (c.pontos or [""])[0], "exemplo_errado": c.pergunta, "exemplo_certo": c.modelo},
                        ensure_ascii=False))])
                return Exercicio(cartao_id=c.id, tipo=c.tipo, tema=c.tema, variante=True, caixa=c.caixa,
                                 dificil=e.dificil, enunciado=f'Corrija para inglês natural: "{v.frase}"',
                                 esperado=v.correcao)
            except Exception:  # noqa: BLE001 - sem variante, revisa a frase original
                log.warning("Variante indisponível para o cartão %s; usando a frase original", c.id, exc_info=True)
        return Exercicio(cartao_id=c.id, tipo=c.tipo, tema=c.tema, enunciado=c.pergunta, variante=False,
                         esperado=c.modelo, caixa=c.caixa, dificil=e.dificil)

    async def _corrigir(self, c: Cartao, enunciado: str, esperado: str | None, resposta: str) -> Correcao:
        pedido = {"tipo_cartao": c.tipo, "tema": c.tema, "enunciado": enunciado,
                  "pontos_esperados": c.pontos or [], "resposta_modelo": esperado or c.modelo or "",
                  "resposta_do_candidato": resposta}
        return await self._llm.structured(
            papel="revisao", system=self._prompts.render("revisao"), schema=Correcao,
            history=[HumanMessage(content=json.dumps(pedido, ensure_ascii=False, indent=1))])

    async def responder(self, cartao_id: int, resposta: str | None = None, nota: Nota | None = None,
                        enunciado: str | None = None, esperado: str | None = None) -> dict[str, Any]:
        """Corrige pela nota dada (sem custo) ou pelo LLM, aplica o Leitner e grava a revisão."""
        dia = hoje(self._s)
        async with self._sm() as db:
            c = await self._cartao(db, cartao_id)
            correcao: Correcao | None = None
            if nota is None:
                if not resposta or not resposta.strip():
                    raise ValueError("Mande a resposta ou a nota.")
                correcao = await self._corrigir(c, enunciado or c.pergunta, esperado, resposta.strip())
                nota = correcao.nota
            estado = estado_de(c)
            reg = avaliar(estado, nota, dia)
            c.caixa, c.proxima, c.erros = estado.caixa, estado.proxima, estado.erros
            db.add(Revisao(cartao_id=c.id, data=reg.data, nota=reg.nota, caixa_antes=reg.caixa_antes,
                           proxima_antes=reg.proxima_antes, caixa_depois=estado.caixa))
            if c.erro_id is not None and (erro := await db.get(Erro, c.erro_id)) is not None:
                if estado.caixa == 5 and nota in ("bom", "facil"):
                    erro.status = "dominado"
                elif nota == "errei" and erro.status == "dominado":
                    erro.status = "reincidente"
            await db.commit()
        saida: dict[str, Any] = {"cartao_id": cartao_id, "nota": nota, "caixa": estado.caixa,
                                 "proxima": estado.proxima.isoformat(), "dificil": estado.dificil,
                                 "intervalo_dias": INTERVALOS[estado.caixa], "resposta_modelo": esperado or c.modelo}
        if correcao is not None:
            saida |= {"certo": correcao.certo, "faltou": correcao.faltou, "errado": correcao.errado,
                      "resposta_ideal": correcao.resposta_ideal}
        return saida

    async def desfazer(self, cartao_id: int) -> dict[str, Any]:
        async with self._sm() as db:
            c = await self._cartao(db, cartao_id)
            if not c.revisoes:
                raise ValueError("Este cartão não tem revisão para desfazer.")
            ultima = c.revisoes[-1]
            estado = estado_de(c)
            desfazer(estado)
            c.caixa, c.proxima, c.erros = estado.caixa, estado.proxima, estado.erros
            await db.delete(ultima)
            await db.commit()
        return {"cartao_id": cartao_id, "caixa": estado.caixa, "proxima": estado.proxima.isoformat()}
