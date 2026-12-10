"""Revisão espaçada: fila do dia, exercício, correção, desfazer e erros mais frequentes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.container import Container
from app.learning.review import CardNotFoundError
from app.llm import BudgetExceededError, MissingKeyError
from app.routers.deps import container
from app.schemas import CartaoFila, ExercicioOut, RespostaRevisao

router = APIRouter(prefix="/api/revisao", tags=["revisão"])


@router.get("/fila", response_model=list[CartaoFila], summary="Cartões de hoje: vencidos e até 4 novos")
async def fila(n: int = Query(12, ge=1, le=50), novos: int = Query(4, ge=0, le=20),
               c: Container = Depends(container)) -> list[CartaoFila]:
    cartoes = await c.review.fila(n, novos)
    return [CartaoFila(id=x.id, tipo=x.tipo, tema=x.tema, caixa=x.caixa, proxima=x.proxima, erros=x.erros)
            for x in cartoes]


@router.get("/resumo", summary="Contagens da revisão e os erros de inglês mais frequentes")
async def resumo(c: Container = Depends(container)) -> dict:
    return await c.review.resumo()


@router.get("/cartoes/{cartao_id}/exercicio", response_model=ExercicioOut, summary="Enunciado do cartão")
async def exercicio(cartao_id: int, c: Container = Depends(container)) -> ExercicioOut:
    try:
        e = await c.review.exercicio(cartao_id)
    except CardNotFoundError as err:
        raise HTTPException(status_code=404, detail="Cartão não encontrado") from err
    return ExercicioOut(cartao_id=e.cartao_id, tipo=e.tipo, tema=e.tema, enunciado=e.enunciado, variante=e.variante,
                        esperado=e.esperado, caixa=e.caixa, dificil=e.dificil)


@router.post("/cartoes/{cartao_id}/resposta", summary="Corrige a resposta (LLM) ou aplica a nota dada")
async def responder(cartao_id: int, body: RespostaRevisao, c: Container = Depends(container)) -> dict:
    try:
        return await c.review.responder(cartao_id, resposta=body.resposta, nota=body.nota,
                                        enunciado=body.enunciado, esperado=body.esperado)
    except CardNotFoundError as err:
        raise HTTPException(status_code=404, detail="Cartão não encontrado") from err
    except (BudgetExceededError, MissingKeyError) as err:
        raise HTTPException(status_code=402, detail=f"{err} Dê a nota você mesmo para seguir sem custo.") from err
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err


@router.post("/cartoes/{cartao_id}/desfazer", summary="Desfaz a última nota do cartão")
async def desfazer(cartao_id: int, c: Container = Depends(container)) -> dict:
    try:
        return await c.review.desfazer(cartao_id)
    except CardNotFoundError as err:
        raise HTTPException(status_code=404, detail="Cartão não encontrado") from err
    except ValueError as err:
        raise HTTPException(status_code=409, detail=str(err)) from err
