"""Saúde do app, perfil importado e gasto do mês."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text

from app.container import Container
from app.models import Perfil
from app.providers import provider_for
from app.routers.deps import container
from app.schemas import PerfilOut, UsoMes
from app.voice.factory import available_stt, available_tts

router = APIRouter(prefix="/api", tags=["sistema"])


@router.get("/saude", summary="Banco, chaves e provedores de voz configurados")
async def saude(c: Container = Depends(container)) -> dict:
    banco = "ok"
    try:
        async with c.sm() as db:
            await db.execute(text("SELECT 1"))
    except Exception as e:  # noqa: BLE001
        banco = f"erro: {e}"
    s = c.settings
    return {
        "banco": banco,
        "chaves_llm": {"openai": bool(s.openai_api_key), "anthropic": bool(s.anthropic_api_key)},
        "stt": {"escolhido": s.stt_provider, "disponiveis": list(available_stt(s))},
        "tts": {"escolhido": s.tts_provider, "disponiveis": list(available_tts(s))},
        "modelos": {papel: {"modelo": m, "provedor": provider_for(m)} for papel, m in
                    (("persona", s.model_persona), ("avaliacao", s.model_avaliacao), ("rapido", s.model_rapido))},
    }


@router.get("/voz/teste", summary="Testa de verdade cada provedor de voz (fração de centavo; guardado por 1 min)")
async def teste_de_voz(forcar: bool = False, c: Container = Depends(container)) -> dict:
    return await c.voice.testar(forcar)


@router.get("/uso/mes", response_model=UsoMes, summary="Gasto do mês contra o teto")
async def uso_mes(c: Container = Depends(container)) -> UsoMes:
    st = await c.usage.status()
    return UsoMes(gasto_usd=round(st.spent, 4), limite_usd=st.limit, restante_usd=round(st.remaining, 4),
                  nivel=st.level.value, por_operacao=await c.usage.month_by_operation())


@router.get("/perfil", response_model=PerfilOut, summary="Perfil importado do bot-interviewer")
async def perfil(c: Container = Depends(container)) -> PerfilOut:
    async with c.sm() as db:
        p = await db.scalar(select(Perfil).order_by(Perfil.id).limit(1))
    if p is None:
        raise HTTPException(status_code=404, detail="Perfil não importado. Rode o importador (README).")
    return PerfilOut(nome=p.nome, cargo_alvo=p.cargo_alvo, nivel_alvo=p.nivel_alvo, mercado_alvo=p.mercado_alvo,
                     fonte=p.fonte, atualizado_em=p.atualizado_em)
