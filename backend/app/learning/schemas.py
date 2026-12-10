"""Saídas estruturadas do aprendizado e da revisão."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Agrupamento(BaseModel):
    indice: int = Field(description="Index of the new error in the input list")
    erro_existente_id: int | None = Field(
        default=None, description="Id of the existing rule that is the SAME rule, or null if none matches")
    regra: str = Field(description="Short general rule in Portuguese (max 120 chars). Reuse the exact text for new "
                                   "errors that share a rule.")


class Consolidacao(BaseModel):
    itens: list[Agrupamento]


class Correcao(BaseModel):
    nota: Literal["errei", "parcial", "bom", "facil"]
    certo: str = Field(description="What the answer got right, in Portuguese, one or two short sentences")
    faltou: str = Field(description="What was missing, in Portuguese; empty if nothing")
    errado: str = Field(description="What was wrong (content or English), in Portuguese; empty if nothing")
    resposta_ideal: str = Field(description="A model answer in natural English, short")


class Variante(BaseModel):
    frase: str = Field(description="A NEW English sentence, in a work or interview context, that contains the same "
                                   "kind of mistake")
    correcao: str = Field(description="The same sentence corrected")
