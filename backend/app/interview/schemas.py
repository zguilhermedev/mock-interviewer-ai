"""Saídas estruturadas pedidas ao LLM."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class TemaPlano(BaseModel):
    tema: str = Field(description="Short topic name, e.g. 'Payments project deep dive'")
    pergunta: str = Field(description="The main question, in English, exactly as the interviewer will ask it")
    objetivo: str = Field(description="What a strong answer must show, for the evaluation (Portuguese)")


class Plano(BaseModel):
    temas: list[TemaPlano] = Field(min_length=2, max_length=10)


class Decisao(BaseModel):
    respondeu: bool = Field(description="Did the candidate's last answer actually address the last question?")
    motivo: str = Field(description="One short sentence explaining the choice")
    acao: Literal["followup", "proximo"] = Field(
        description="followup: dig deeper into the same topic; proximo: move to the next topic")
    angulo: str = Field(default="", description=(
        "If followup: the NEW aspect to ask about, in one short phrase, different from every question already "
        "asked on this topic. Empty if proximo."))


class ErroIngles(BaseModel):
    trecho: str = Field(description="The candidate's exact words that contain the error")
    correcao: str = Field(description="The corrected version")
    tipo: Literal[
        "Tempo verbal", "Preposição", "Artigo", "Concordância", "Ordem das palavras", "Pergunta/auxiliar",
        "Collocation", "Falso cognato", "Vocabulário", "Outro",
    ]
    explicacao: str = Field(description="Why, in one short sentence in Portuguese")


class FrasePoucoNatural(BaseModel):
    trecho: str
    sugestao: str = Field(description="How a native speaker would say it")


class AnaliseResposta(BaseModel):
    erros: list[ErroIngles] = Field(default_factory=list)
    pouco_natural: list[FrasePoucoNatural] = Field(default_factory=list)
    lacunas_vocabulario: list[str] = Field(
        default_factory=list, description="Words or expressions the candidate lacked (Portuguese words used, vague terms)")
    respondeu_a_pergunta: bool
    notas_conteudo: str = Field(description="2-3 sentences in Portuguese on content quality, for the rubric")
