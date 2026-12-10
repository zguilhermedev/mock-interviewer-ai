"""Regras da persona checadas nas falas gravadas, sem chamar o LLM (prompts/personas/*.md).

- No máximo uma pergunta por fala.
- No máximo ~60 palavras por fala (a abertura, com apresentação e agenda, pode ir até 110).
- Só inglês.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

MAX_PALAVRAS = 60
MAX_PALAVRAS_ABERTURA = 110
_PORTUGUES = re.compile(r"\b(você|voce|não|nao|obrigad[oa]|então|porque|também|tambem|está|esta resposta|muito)\b",
                        re.IGNORECASE)


def checar_fala(texto: str, abertura: bool = False) -> list[str]:
    problemas = []
    perguntas = texto.count("?")
    if perguntas > 1:
        problemas.append(f"{perguntas} perguntas na mesma fala")
    n = len(texto.split())
    limite = MAX_PALAVRAS_ABERTURA if abertura else MAX_PALAVRAS
    if n > limite:
        problemas.append(f"{n} palavras (limite {limite})")
    if _PORTUGUES.search(texto):
        problemas.append("trecho em português")
    return problemas


def checar_sessoes(falas: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """`falas`: {"sessao_id", "ordem", "texto"} das falas do entrevistador, em ordem."""
    total, violacoes = 0, []
    primeira: dict[int, int] = {}
    for f in falas:
        sid, ordem = int(f["sessao_id"]), int(f["ordem"])
        abertura = primeira.setdefault(sid, ordem) == ordem
        total += 1
        if problemas := checar_fala(str(f["texto"]), abertura):
            violacoes.append({"sessao_id": sid, "ordem": ordem, "problemas": problemas, "texto": str(f["texto"])[:160]})
    return {"falas": total, "dentro_das_regras": round(1 - len(violacoes) / total, 3) if total else 1.0,
            "violacoes": violacoes}
