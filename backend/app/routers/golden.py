"""Golden set pela tela: listar, revisar (editar os erros esperados, confirmar, descartar) e importar."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.config import REPO_ROOT
from app.container import Container
from app.golden.importar import arquivos_padrao, importar_itens
from app.models import GoldenItem
from app.routers.deps import container
from app.schemas import GoldenAtualizar, GoldenItemOut

router = APIRouter(prefix="/api/golden", tags=["golden set"])


def _out(i: GoldenItem) -> GoldenItemOut:
    return GoldenItemOut(id=i.id, chave=i.chave, origem=i.origem, pergunta=i.pergunta, resposta=i.resposta,
                         erros_esperados=i.erros_esperados or [], status=i.status, observacao=i.observacao)


@router.get("", response_model=list[GoldenItemOut], summary="Itens do golden set")
async def listar(c: Container = Depends(container)) -> list[GoldenItemOut]:
    async with c.sm() as db:
        itens = (await db.scalars(select(GoldenItem).order_by(GoldenItem.origem.desc(), GoldenItem.id))).all()
    return [_out(i) for i in itens]


@router.put("/{item_id}", response_model=GoldenItemOut, summary="Atualiza os erros esperados ou o status")
async def atualizar(item_id: int, body: GoldenAtualizar, c: Container = Depends(container)) -> GoldenItemOut:
    async with c.sm() as db:
        item = await db.get(GoldenItem, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Item não encontrado")
        if body.erros_esperados is not None:
            fora = [e.trecho for e in body.erros_esperados if e.trecho.lower() not in item.resposta.lower()]
            if fora:
                raise HTTPException(status_code=422, detail=f"Trecho que não está na resposta: {fora[0]!r}")
            item.erros_esperados = [e.model_dump() for e in body.erros_esperados]
        if body.status is not None:
            item.status = body.status
        if body.observacao is not None:
            item.observacao = body.observacao
        await db.commit()
        await db.refresh(item)
        return _out(item)


@router.post("/importar", summary="Importa os arquivos do golden set (o que já foi revisado não muda)")
async def importar(c: Container = Depends(container)) -> dict:
    arquivos = arquivos_padrao(REPO_ROOT, c.settings.data_dir)
    if not arquivos:
        raise HTTPException(status_code=404, detail="Nenhum arquivo de golden set encontrado.")
    return await importar_itens(c.sm, arquivos)
