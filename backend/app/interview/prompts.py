"""Carrega os prompts versionados em prompts/ (Markdown com variáveis $nome) e as rubricas."""

from __future__ import annotations

import hashlib
from functools import cache
from pathlib import Path
from string import Template

import yaml


class Prompts:
    def __init__(self, base_dir: Path) -> None:
        self._dir = base_dir

    @cache  # noqa: B019 - poucos arquivos, a instância vive o app inteiro
    def _read(self, name: str) -> str:
        return (self._dir / f"{name}.md").read_text(encoding="utf-8")

    def render(self, name: str, **values: object) -> str:
        return Template(self._read(name)).safe_substitute({k: str(v) for k, v in values.items()})

    def version(self, name: str) -> str:
        """Hash curto do arquivo, para registrar nos traces qual versão do prompt foi usada."""
        return hashlib.sha1(self._read(name).encode()).hexdigest()[:8]

    @cache  # noqa: B019
    def rubricas(self) -> dict:
        with open(self._dir / "rubricas.yaml", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def rubrica(self, etapa: str) -> dict:
        r = self.rubricas()
        return {"etapa": etapa, "criterios": r["etapas"][etapa], "barra": r["barra"], "escala": r["escala"]}
