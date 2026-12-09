"""Sessões de entrevista por texto (fase 0). A voz entra na fase 1, pelo WebSocket."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.container import Container
from app.interview.service import SessionClosedError, SessionNotFoundError, TurnResult
from app.llm import BudgetExceededError
from app.models import Sessao
from app.routers.deps import container
from app.schemas import IniciarSessao, Mensagem, Resposta, ResultadoTurno, SessaoDetalhe, SessaoResumo, TurnoOut

router = APIRouter(prefix="/api/sessoes", tags=["sessões"])


def _out(r: TurnResult) -> ResultadoTurno:
    return ResultadoTurno(sessao_id=r.sessao_id, mensagens=[Mensagem.model_validate(m) for m in r.mensagens],
                          encerrada=r.encerrada, avaliacao_md=r.avaliacao_md)


@router.post("", response_model=ResultadoTurno, summary="Começa uma entrevista")
async def iniciar(body: IniciarSessao, c: Container = Depends(container)) -> ResultadoTurno:
    try:
        return _out(await c.interviews.start(body.etapa, body.processo_id, body.max_temas))
    except BudgetExceededError as e:
        raise HTTPException(status_code=402, detail=str(e)) from e


@router.post("/{sessao_id}/respostas", response_model=ResultadoTurno, summary="Envia a resposta do candidato")
async def responder(sessao_id: int, body: Resposta, c: Container = Depends(container)) -> ResultadoTurno:
    try:
        return _out(await c.interviews.answer(sessao_id, body.texto))
    except SessionNotFoundError as e:
        raise HTTPException(status_code=404, detail="Sessão não encontrada") from e
    except SessionClosedError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except BudgetExceededError as e:
        raise HTTPException(status_code=402, detail=str(e)) from e


@router.post("/{sessao_id}/encerrar", response_model=ResultadoTurno, summary="Encerra e gera a avaliação")
async def encerrar(sessao_id: int, c: Container = Depends(container)) -> ResultadoTurno:
    try:
        return _out(await c.interviews.end(sessao_id))
    except SessionNotFoundError as e:
        raise HTTPException(status_code=404, detail="Sessão não encontrada") from e
    except SessionClosedError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.get("", response_model=list[SessaoResumo], summary="Lista as sessões, mais recentes primeiro")
async def listar(c: Container = Depends(container)) -> list[SessaoResumo]:
    async with c.sm() as db:
        sessoes = (await db.scalars(
            select(Sessao).options(selectinload(Sessao.avaliacao)).order_by(Sessao.id.desc()).limit(100))).all()
    return [SessaoResumo(id=s.id, tipo=s.tipo, etapa=s.etapa, persona=s.persona, status=s.status,
                         iniciada_em=s.iniciada_em, encerrada_em=s.encerrada_em,
                         veredito=s.avaliacao.veredito if s.avaliacao else None,
                         nota_geral=s.avaliacao.nota_geral if s.avaliacao else None) for s in sessoes]


@router.get("/{sessao_id}", response_model=SessaoDetalhe, summary="Transcrição, análises e avaliação")
async def detalhe(sessao_id: int, c: Container = Depends(container)) -> SessaoDetalhe:
    async with c.sm() as db:
        s = await db.scalar(select(Sessao).where(Sessao.id == sessao_id)
                            .options(selectinload(Sessao.turnos), selectinload(Sessao.avaliacao)))
    if s is None:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")
    return SessaoDetalhe(
        id=s.id, tipo=s.tipo, etapa=s.etapa, persona=s.persona, status=s.status, iniciada_em=s.iniciada_em,
        encerrada_em=s.encerrada_em, veredito=s.avaliacao.veredito if s.avaliacao else None,
        nota_geral=s.avaliacao.nota_geral if s.avaliacao else None,
        turnos=[TurnoOut(ordem=t.ordem, falante=t.falante, texto=t.texto, analise=t.analise) for t in s.turnos],
        avaliacao_md=s.avaliacao.relatorio_md if s.avaliacao else None)
