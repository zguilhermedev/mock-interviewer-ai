"""Tabela de preços (config/precos.yaml) e cálculo do custo de cada chamada.

Sem dependências do resto do app, para poder ser testado isoladamente.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class UnknownPriceError(KeyError):
    """Modelo ou provedor sem preço na tabela. Melhor falhar do que registrar custo zero sem querer."""


@dataclass(frozen=True)
class LLMPrice:
    """Preços em US$ por milhão de tokens."""

    input: float
    output: float
    cache_read: float
    cache_write: float


@dataclass(frozen=True)
class Pricing:
    llm: dict[str, LLMPrice]
    stt: dict[str, dict[str, float]]
    tts: dict[str, dict[str, float]]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Pricing:
        llm = {
            nome: LLMPrice(
                input=float(p["input"]),
                output=float(p["output"]),
                cache_read=float(p.get("cache_read", p["input"])),
                cache_write=float(p.get("cache_write", p["input"])),
            )
            for nome, p in (data.get("llm") or {}).items()
        }
        stt = {nome: {k: float(v) for k, v in p.items()} for nome, p in (data.get("stt") or {}).items()}
        tts = {nome: {k: float(v) for k, v in p.items()} for nome, p in (data.get("tts") or {}).items()}
        return cls(llm=llm, stt=stt, tts=tts)

    @classmethod
    def load(cls, path: Path | str) -> Pricing:
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(yaml.safe_load(f) or {})

    def llm_cost(
        self,
        model: str,
        *,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int = 0,
        cache_write_tokens: int = 0,
    ) -> float:
        """Custo de uma chamada. `input_tokens` são só os tokens de entrada fora do cache."""
        p = self.llm.get(model)
        if p is None:
            raise UnknownPriceError(f"Modelo sem preço em precos.yaml: {model}")
        total = (
            input_tokens * p.input
            + output_tokens * p.output
            + cache_read_tokens * p.cache_read
            + cache_write_tokens * p.cache_write
        )
        return total / 1_000_000

    def stt_cost(self, provider: str, seconds: float) -> float:
        p = self.stt.get(provider)
        if p is None:
            raise UnknownPriceError(f"Provedor de STT sem preço em precos.yaml: {provider}")
        cobrado = max(seconds, p.get("minimo_segundos", 0.0))
        if "por_minuto" in p:
            return cobrado / 60 * p["por_minuto"]
        if "por_hora" in p:
            return cobrado / 3600 * p["por_hora"]
        return 0.0

    def tts_cost(self, provider: str, characters: int) -> float:
        p = self.tts.get(provider)
        if p is None:
            raise UnknownPriceError(f"Provedor de TTS sem preço em precos.yaml: {provider}")
        return characters / 1_000_000 * p.get("por_milhao_caracteres", 0.0)
