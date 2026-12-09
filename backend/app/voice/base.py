"""Interfaces de STT e TTS e os tipos que trafegam entre elas."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


class ProviderError(Exception):
    """Falha de um provedor de voz (rede, chave inválida, resposta inesperada)."""


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float
    confidence: float | None = None


@dataclass(frozen=True)
class Transcript:
    text: str
    duration_s: float
    provider: str
    words: list[Word] = field(default_factory=list)


@dataclass(frozen=True)
class Speech:
    audio: bytes
    mime: str
    characters: int
    provider: str


class SpeechToText(Protocol):
    name: str  # chave do provedor em precos.yaml

    async def transcribe(self, audio: bytes, mime: str) -> Transcript: ...


class TextToSpeech(Protocol):
    name: str  # chave do provedor em precos.yaml

    async def synthesize(self, text: str, voice: str, speed: float = 1.0) -> Speech: ...
