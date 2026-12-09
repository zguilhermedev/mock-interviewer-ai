"""Registro de custo por chamada e soma do gasto do mês (tabela `uso`)."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.budget.guard import BudgetStatus, evaluate, month_start
from app.config import Settings
from app.models import Uso


class UsageRecorder:
    def __init__(self, sm: async_sessionmaker[AsyncSession], settings: Settings) -> None:
        self._sm = sm
        self._s = settings

    async def record(
        self,
        *,
        operacao: str,
        provedor: str,
        quantidade: float,
        unidade: str,
        custo_usd: float,
        modelo: str | None = None,
        papel: str | None = None,
        sessao_id: int | None = None,
        detalhes: dict | None = None,
    ) -> None:
        async with self._sm() as db:
            db.add(Uso(operacao=operacao, provedor=provedor, modelo=modelo, papel=papel, quantidade=quantidade,
                       unidade=unidade, custo_usd=custo_usd, sessao_id=sessao_id, detalhes=detalhes))
            await db.commit()

    async def month_spent(self) -> float:
        hoje = datetime.now(ZoneInfo(self._s.timezone)).date()
        inicio = month_start(hoje, self._s.timezone)
        async with self._sm() as db:
            total = await db.scalar(select(func.coalesce(func.sum(Uso.custo_usd), 0.0)).where(Uso.criado_em >= inicio))
        return float(total or 0.0)

    async def month_by_operation(self) -> dict[str, float]:
        hoje = datetime.now(ZoneInfo(self._s.timezone)).date()
        inicio = month_start(hoje, self._s.timezone)
        async with self._sm() as db:
            rows = await db.execute(
                select(Uso.operacao, func.sum(Uso.custo_usd)).where(Uso.criado_em >= inicio).group_by(Uso.operacao))
        return {op: round(float(v or 0.0), 4) for op, v in rows.all()}

    async def status(self) -> BudgetStatus:
        return evaluate(await self.month_spent(), self._s.monthly_budget_usd, self._s.budget_warn_fraction)
