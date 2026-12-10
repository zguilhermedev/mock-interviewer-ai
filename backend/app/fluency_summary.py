"""Médias de fluência das respostas faladas de uma sessão. Sem dependências."""

from __future__ import annotations

from collections.abc import Iterable, Mapping


def media_fluencia(turnos: Iterable[Mapping[str, float | int | None]]) -> dict[str, float | int] | None:
    """Média ponderada pela duração (respostas longas pesam mais); None se nenhuma resposta foi falada."""
    falados = [t for t in turnos if t.get("duracao_s")]
    if not falados:
        return None
    total = sum(float(t["duracao_s"] or 0) for t in falados)

    def ponderada(campo: str) -> float:
        return round(sum(float(t.get(campo) or 0) * float(t["duracao_s"] or 0) for t in falados) / total, 1)

    return {"respostas_faladas": len(falados), "minutos_falados": round(total / 60, 1),
            "palavras_por_minuto": ponderada("palavras_por_minuto"),
            "fillers_por_minuto": ponderada("fillers_por_minuto"),
            "pausas_longas": int(sum(int(t.get("pausas_longas") or 0) for t in falados))}
