"""Modelos de entrada e saída da API."""

from __future__ import annotations

from datetime import date, datetime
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
    duracao_s: float | None = None
    palavras_por_minuto: float | None = None
    pausas_longas: int | None = None
    fillers_por_minuto: float | None = None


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
    fluencia: dict | None = None  # médias das respostas faladas
    latencia: dict | None = None  # mediana e p90 de cada etapa do turno por voz
    cartoes_criados: int = 0
    custo_usd: float = 0.0
    tempos_llm_ms: dict[str, int] | None = None  # mediana de cada chamada ao LLM, por papel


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


class CartaoFila(BaseModel):
    id: int
    tipo: str
    tema: str
    caixa: int
    proxima: date
    erros: int


class ExercicioOut(BaseModel):
    cartao_id: int
    tipo: str
    tema: str
    enunciado: str
    variante: bool
    esperado: str | None
    caixa: int
    dificil: bool


class RespostaRevisao(BaseModel):
    resposta: str | None = Field(default=None, max_length=4000)
    nota: Literal["errei", "parcial", "bom", "facil"] | None = None
    enunciado: str | None = Field(default=None, max_length=2000)  # o da variante, quando houve
    esperado: str | None = Field(default=None, max_length=2000)


class ErroEsperado(BaseModel):
    trecho: str = Field(min_length=1, max_length=500)
    correcao: str = Field(min_length=1, max_length=500)
    tipo: str = Field(default="Outro", max_length=40)
    explicacao: str = Field(default="", max_length=400)


class GoldenItemOut(BaseModel):
    id: int
    chave: str
    origem: str
    pergunta: str
    resposta: str
    erros_esperados: list[dict]
    status: str
    observacao: str | None = None


class GoldenAtualizar(BaseModel):
    erros_esperados: list[ErroEsperado] | None = None
    status: Literal["pendente", "revisado", "descartado"] | None = None
    observacao: str | None = Field(default=None, max_length=1000)
