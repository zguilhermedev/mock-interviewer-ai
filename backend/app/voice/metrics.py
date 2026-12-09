"""Métricas de fluência tiradas do áudio transcrito: ritmo, pausas longas e hesitações."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.voice.base import Transcript

FILLERS = {"uh", "um", "uhm", "erm", "er", "hmm", "mm"}
PAUSA_LONGA_S = 1.0


@dataclass(frozen=True)
class Fluency:
    words_per_minute: float | None
    long_pauses: int | None
    fillers_per_minute: float | None


def _normaliza(palavra: str) -> str:
    return re.sub(r"[^a-z]", "", palavra.lower())


def fluency(t: Transcript) -> Fluency:
    """Sem timestamps por palavra (whisper.cpp às vezes não manda), pausas ficam como None."""
    if t.duration_s <= 0:
        return Fluency(None, None, None)
    minutos = t.duration_s / 60
    if t.words:
        tokens = [_normaliza(w.text) for w in t.words]
        fillers = sum(1 for p in tokens if p in FILLERS)
        faladas = sum(1 for p in tokens if p and p not in FILLERS)
        pausas = sum(1 for a, b in zip(t.words, t.words[1:], strict=False) if b.start - a.end >= PAUSA_LONGA_S)
        return Fluency(round(faladas / minutos, 1), pausas, round(fillers / minutos, 1))
    tokens = [_normaliza(p) for p in t.text.split()]
    fillers = sum(1 for p in tokens if p in FILLERS)
    faladas = sum(1 for p in tokens if p and p not in FILLERS)
    return Fluency(round(faladas / minutos, 1), None, round(fillers / minutos, 1))
