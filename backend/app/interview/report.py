"""Lê o cabeçalho do relatório de avaliação (veredito, nota, nível) para guardar em colunas."""

from __future__ import annotations

import re
from dataclasses import dataclass

_VEREDITO = re.compile(r"\*\*Veredito:\*\*\s*([^\n]+)", re.IGNORECASE)
_NOTA = re.compile(r"\*\*Nota geral:\*\*\s*([0-9]+(?:[.,][0-9]+)?)", re.IGNORECASE)
_NIVEL = re.compile(r"\*\*N[ií]vel demonstrado:\*\*\s*([^\n.]+)", re.IGNORECASE)
_VEREDITOS = ("Aprovado com ressalvas", "Aprovado", "Reprovado")


@dataclass(frozen=True)
class ReportHeader:
    veredito: str | None
    nota_geral: float | None
    nivel_demonstrado: str | None


def parse_header(md: str) -> ReportHeader:
    veredito = None
    if m := _VEREDITO.search(md):
        linha = m.group(1)
        veredito = next((v for v in _VEREDITOS if v.lower() in linha.lower()), linha.strip()[:40])
    nota = float(m.group(1).replace(",", ".")) if (m := _NOTA.search(md)) else None
    nivel = m.group(1).strip()[:60] if (m := _NIVEL.search(md)) else None
    return ReportHeader(veredito, nota, nivel)
