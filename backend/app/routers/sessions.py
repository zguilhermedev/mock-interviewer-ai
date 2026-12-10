"""Sessões de entrevista por REST (texto). A sessão por voz usa o WebSocket em routers/ws.py."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.container import Container
from app.interview.service import SessionClosedError, SessionNotFoundError, TurnResult
from app.llm import BudgetExceededError
from app.fluency_summary import media_fluencia
from app.latency import resumo as resumo_latencia
from app.latency import tempos_por_papel
from app.models import Cartao, LatenciaTurno, Sessao, Uso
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


@router.post("/{sessao_id}/cancelar", summary="Encerra sem avaliação (sem custo)")
async def cancelar(sessao_id: int, c: Container = Depends(container)) -> dict:
    try:
        return {"sessao_id": sessao_id, "status": await c.interviews.cancel(sessao_id)}
    except SessionNotFoundError as e:
        raise HTTPException(status_code=404, detail="Sessão não encontrada") from e


@router.get("", response_model=list[SessaoResumo], summary="Lista as sessões, mais recentes primeiro")
async def listar(c: Container = Depends(container)) -> list[SessaoResumo]:
    async with c.sm() as db:
        sessoes = (await db.scalars(
            select(Sessao).options(selectinload(Sessao.avaliacao)).order_by(Sessao.id.desc()).limit(100))).all()
    return [SessaoResumo(id=s.id, tipo=s.tipo, etapa=s.etapa, persona=s.persona, status=s.status,
                         iniciada_em=s.iniciada_em, encerrada_em=s.encerrada_em,
                         veredito=s.avaliacao.veredito if s.avaliacao else None,
                         nota_geral=s.avaliacao.nota_geral if s.avaliacao else None) for s in sessoes]


@router.get("/{sessao_id}", response_model=SessaoDetalhe, summary="Transcrição, análises, avaliação e métricas")
async def detalhe(sessao_id: int, c: Container = Depends(container)) -> SessaoDetalhe:
    async with c.sm() as db:
        s = await db.scalar(select(Sessao).where(Sessao.id == sessao_id)
                            .options(selectinload(Sessao.turnos), selectinload(Sessao.avaliacao)))
        if s is None:
            raise HTTPException(status_code=404, detail="Sessão não encontrada")
        latencias = (await db.scalars(select(LatenciaTurno).where(LatenciaTurno.sessao_id == sessao_id))).all()
        cartoes = await db.scalar(select(func.count()).select_from(Cartao)
                                  .where(Cartao.fonte == f"entrevista {sessao_id}"))
        custo = await db.scalar(select(func.coalesce(func.sum(Uso.custo_usd), 0.0)).where(Uso.sessao_id == sessao_id))
        llm = (await db.execute(select(Uso.papel, Uso.detalhes).where(Uso.sessao_id == sessao_id,
                                                                       Uso.operacao == "llm"))).all()
    turnos = [TurnoOut(ordem=t.ordem, falante=t.falante, texto=t.texto, analise=t.analise, duracao_s=t.duracao_s,
                       palavras_por_minuto=t.palavras_por_minuto, pausas_longas=t.pausas_longas,
                       fillers_por_minuto=t.fillers_por_minuto) for t in s.turnos]
    return SessaoDetalhe(
        id=s.id, tipo=s.tipo, etapa=s.etapa, persona=s.persona, status=s.status, iniciada_em=s.iniciada_em,
        encerrada_em=s.encerrada_em, veredito=s.avaliacao.veredito if s.avaliacao else None,
        nota_geral=s.avaliacao.nota_geral if s.avaliacao else None, turnos=turnos,
        avaliacao_md=s.avaliacao.relatorio_md if s.avaliacao else None,
        fluencia=media_fluencia(t.model_dump() for t in turnos if t.falante == "candidato"),
        latencia=resumo_latencia(
            {"stt_ms": x.stt_ms, "primeiro_token_ms": x.primeiro_token_ms, "primeiro_audio_ms": x.primeiro_audio_ms,
             "total_ms": x.total_ms} for x in latencias) if latencias else None,
        cartoes_criados=int(cartoes or 0), custo_usd=round(float(custo or 0.0), 4),
        tempos_llm_ms=tempos_por_papel((papel, detalhes) for papel, detalhes in llm) or None)
