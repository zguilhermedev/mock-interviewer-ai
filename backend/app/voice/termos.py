"""Termos técnicos para o reconhecimento de voz (keyterm da Deepgram). Sem dependências."""

from __future__ import annotations

from pathlib import Path


def carregar_termos(arquivo: Path, extras: str = "") -> list[str]:
    """Termos do arquivo (um por linha, # comenta) mais os extras separados por vírgula, sem repetir."""
    termos: list[str] = []
    if arquivo.is_file():
        termos += [linha.strip() for linha in arquivo.read_text(encoding="utf-8").splitlines()
                   if linha.strip() and not linha.lstrip().startswith("#")]
    termos += [t.strip() for t in extras.split(",") if t.strip()]
    unicos: dict[str, str] = {}
    for t in termos:
        unicos.setdefault(t.lower(), t)
    return list(unicos.values())
