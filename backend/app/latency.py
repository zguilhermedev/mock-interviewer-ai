"""Resumo das latências dos turnos (meta: persona falando até 3,5 s depois de soltar a tecla). Sem dependências."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from statistics import median

META_MS = 3500
CAMPOS = ("stt_ms", "primeiro_token_ms", "primeiro_audio_ms", "total_ms")


def _percentil(valores: list[int], p: float) -> int:
    ordenados = sorted(valores)
    k = max(0, min(len(ordenados) - 1, round(p * (len(ordenados) - 1))))
    return ordenados[k]


def resumo(linhas: Iterable[Mapping[str, int | None]]) -> dict[str, object]:
    """Mediana e p90 de cada etapa, e a fração de turnos com a persona falando dentro da meta."""
    linhas = list(linhas)
    saida: dict[str, object] = {"turnos": len(linhas), "meta_ms": META_MS}
    for campo in CAMPOS:
        valores = [int(v) for linha in linhas if (v := linha.get(campo)) is not None]
        saida[campo] = {"mediana": int(median(valores)), "p90": _percentil(valores, 0.9)} if valores else None
    audio = [int(v) for linha in linhas if (v := linha.get("primeiro_audio_ms")) is not None]
    saida["dentro_da_meta"] = round(sum(1 for v in audio if v <= META_MS) / len(audio), 2) if audio else None
    return saida


def tempos_por_papel(linhas: Iterable[tuple[str | None, Mapping[str, object] | None]]) -> dict[str, int]:
    """Mediana em ms de cada papel do LLM (decidir, persona, análise...), pelos detalhes gravados em `uso`."""
    por_papel: dict[str, list[int]] = {}
    for papel, detalhes in linhas:
        ms = (detalhes or {}).get("ms")
        if papel and isinstance(ms, int | float):
            por_papel.setdefault(papel, []).append(int(ms))
    return {p: int(median(v)) for p, v in sorted(por_papel.items())}
