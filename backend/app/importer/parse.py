"""Leitura dos arquivos do bot-interviewer, sem banco: perfil.md, processos e baralho.json.

Funções puras, testadas em tests/test_importer.py.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

_FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)


def split_frontmatter(md: str) -> tuple[dict[str, Any], str]:
    m = _FRONTMATTER.match(md)
    if not m:
        return {}, md
    meta = yaml.safe_load(m.group(1)) or {}
    return (meta if isinstance(meta, dict) else {}), m.group(2)


@dataclass
class PerfilImport:
    nome: str
    cargo_alvo: str | None
    nivel_alvo: str | None
    mercado_alvo: str | None
    linguagem_live_coding: str | None
    fonte: str | None
    perfil_md: str


def parse_perfil(md: str) -> PerfilImport:
    meta, _ = split_frontmatter(md)

    def campo(nome: str) -> str | None:
        v = meta.get(nome)
        return str(v).strip() if v not in (None, "") else None

    return PerfilImport(
        nome=campo("nome") or "Candidato",
        cargo_alvo=campo("cargo_alvo_padrao"),
        nivel_alvo=campo("nivel_alvo_padrao"),
        mercado_alvo=campo("mercado_alvo"),
        linguagem_live_coding=campo("linguagem_live_coding"),
        fonte=campo("fonte"),
        perfil_md=md,
    )


@dataclass
class RevisaoImport:
    data: date
    nota: str
    caixa_antes: int
    proxima_antes: date


@dataclass
class CartaoImport:
    codigo: str
    tema: str
    pergunta: str
    pontos: list[str]
    modelo: str
    fonte: str
    criado: date
    caixa: int
    proxima: date
    erros: int
    suspenso: bool
    revisoes: list[RevisaoImport] = field(default_factory=list)


def parse_baralho(raw: str | dict, hoje: date | None = None) -> list[CartaoImport]:
    dados = json.loads(raw) if isinstance(raw, str) else raw
    hoje = hoje or date.today()
    cartoes = []
    for c in dados.get("cartoes", []):
        if not c.get("pergunta") or not c.get("id"):
            continue
        criado = date.fromisoformat(c["criado"]) if c.get("criado") else hoje
        cartoes.append(CartaoImport(
            codigo=c["id"], tema=c.get("tema", ""), pergunta=c["pergunta"], pontos=list(c.get("pontos") or []),
            modelo=c.get("modelo", ""), fonte=c.get("fonte", ""), criado=criado, caixa=int(c.get("caixa", 1)),
            proxima=date.fromisoformat(c["proxima"]) if c.get("proxima") else criado,
            erros=int(c.get("erros", 0)), suspenso=bool(c.get("suspenso", False)),
            revisoes=[RevisaoImport(data=date.fromisoformat(h["data"]), nota=h["nota"],
                                    caixa_antes=int(h["caixa_antes"]),
                                    proxima_antes=date.fromisoformat(h["proxima_antes"]))
                      for h in c.get("historico") or []],
        ))
    return cartoes


@dataclass
class ProcessoImport:
    slug: str
    empresa: str | None
    cargo: str | None
    nivel: str | None
    status: str
    processo_md: str


def parse_processo(slug: str, md: str) -> ProcessoImport:
    meta, _ = split_frontmatter(md)
    return ProcessoImport(
        slug=slug, empresa=meta.get("empresa"), cargo=meta.get("cargo"), nivel=meta.get("nivel"),
        status=str(meta.get("status") or "ativo"), processo_md=md)


@dataclass
class Origem:
    """O que existe na pasta do bot-interviewer."""

    perfil: Path | None
    curriculos: list[Path]
    baralho: Path | None
    processos: list[Path]


def scan(base: Path) -> Origem:
    def existe(p: Path) -> Path | None:
        return p if p.is_file() else None

    curriculos = [p for p in (base / "perfil" / "curriculo.md", base / "curriculo" / "curriculo-final.md") if p.is_file()]
    processos = sorted((base / "processos").glob("*/processo.md")) if (base / "processos").is_dir() else []
    return Origem(perfil=existe(base / "perfil" / "perfil.md"), curriculos=curriculos,
                  baralho=existe(base / "flashcards" / "baralho.json"), processos=processos)
