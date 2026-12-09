"""Modelos de entrada e saída da API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Etapa = Literal["rh", "tecnica", "final"]


class IniciarSessao(BaseModel):
    etapa: Etapa
    processo_id: int | None = None
    max_temas: int = Field(default=5, ge=2, le=8)


class Resposta(BaseModel):
    texto: str = Field(min_length=1, max_length=8000)


class Mensagem(BaseModel):
    papel: Literal["entrevistador", "candidato"]
    texto: str


class ResultadoTurno(BaseModel):
    sessao_id: int
    mensagens: list[Mensagem]
    encerrada: bool
    avaliacao_md: str | None = None


class TurnoOut(BaseModel):
    ordem: int
    falante: str
    texto: str
    analise: dict | None = None


class SessaoResumo(BaseModel):
    id: int
    tipo: str
    etapa: str | None
    persona: str | None
    status: str
    iniciada_em: datetime
    encerrada_em: datetime | None
    veredito: str | None = None
    nota_geral: float | None = None


class SessaoDetalhe(SessaoResumo):
    turnos: list[TurnoOut]
    avaliacao_md: str | None = None


class UsoMes(BaseModel):
    gasto_usd: float
    limite_usd: float
    restante_usd: float
    nivel: str
    por_operacao: dict[str, float]


class PerfilOut(BaseModel):
    nome: str
    cargo_alvo: str | None
    nivel_alvo: str | None
    mercado_alvo: str | None
    fonte: str | None
    atualizado_em: datetime
