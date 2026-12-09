"""Regras do teto mensal: quando avisar, quando economizar e quando bloquear.

Funções puras; quem soma o gasto do mês é app/usage.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from enum import StrEnum
from zoneinfo import ZoneInfo


class BudgetLevel(StrEnum):
    OK = "ok"          # gasto abaixo do aviso
    WARN = "aviso"     # passou do aviso: economiza (persona no modelo rápido, voz local se houver)
    BLOCKED = "bloqueado"  # passou do teto: nenhuma sessão nova até o mês virar


@dataclass(frozen=True)
class BudgetStatus:
    spent: float
    limit: float
    level: BudgetLevel

    @property
    def fraction(self) -> float:
        return self.spent / self.limit if self.limit > 0 else 1.0

    @property
    def remaining(self) -> float:
        return max(0.0, self.limit - self.spent)


def evaluate(spent: float, limit: float, warn_fraction: float = 0.8) -> BudgetStatus:
    if limit <= 0 or spent >= limit:
        level = BudgetLevel.BLOCKED
    elif spent >= limit * warn_fraction:
        level = BudgetLevel.WARN
    else:
        level = BudgetLevel.OK
    return BudgetStatus(spent=round(spent, 6), limit=limit, level=level)


def can_start_session(status: BudgetStatus) -> bool:
    return status.level is not BudgetLevel.BLOCKED


def persona_model(status: BudgetStatus, normal: str, cheap: str) -> str:
    """No aviso, a persona passa para o modelo rápido. A avaliação final não muda."""
    return cheap if status.level is not BudgetLevel.OK else normal


def prefer_local_voice(status: BudgetStatus) -> bool:
    return status.level is not BudgetLevel.OK


def month_start(today: date, tz: str) -> datetime:
    """Início do mês corrente no fuso do usuário, para somar o gasto do mês."""
    return datetime.combine(today.replace(day=1), time.min, tzinfo=ZoneInfo(tz))
