"""Encadeia provedores: se o primeiro falhar, tenta o próximo. A RX 580 desligada não para a sessão."""

from __future__ import annotations

import logging
from collections.abc import Sequence

from app.voice.base import ProviderError, Speech, SpeechToText, TextToSpeech, Transcript

log = logging.getLogger(__name__)


class AllProvidersFailedError(ProviderError):
    def __init__(self, kind: str, errors: dict[str, str]) -> None:
        self.errors = errors
        detalhe = "; ".join(f"{nome}: {erro}" for nome, erro in errors.items()) or "nenhum provedor configurado"
        super().__init__(f"Nenhum provedor de {kind} respondeu ({detalhe})")


class FallbackSTT:
    def __init__(self, providers: Sequence[SpeechToText]) -> None:
        self.providers = list(providers)
        self.name = "+".join(p.name for p in self.providers)

    async def transcribe(self, audio: bytes, mime: str) -> Transcript:
        erros: dict[str, str] = {}
        for p in self.providers:
            try:
                return await p.transcribe(audio, mime)
            except Exception as e:  # noqa: BLE001 - qualquer falha passa para o próximo
                log.warning("STT %s falhou: %s", p.name, e)
                erros[p.name] = str(e) or type(e).__name__
        raise AllProvidersFailedError("STT", erros)


class FallbackTTS:
    def __init__(self, providers: Sequence[TextToSpeech]) -> None:
        self.providers = list(providers)
        self.name = "+".join(p.name for p in self.providers)

    async def synthesize(self, text: str, voice: str, speed: float = 1.0) -> Speech:
        erros: dict[str, str] = {}
        for p in self.providers:
            try:
                return await p.synthesize(text, voice, speed)
            except Exception as e:  # noqa: BLE001
                log.warning("TTS %s falhou: %s", p.name, e)
                erros[p.name] = str(e) or type(e).__name__
        raise AllProvidersFailedError("TTS", erros)


def ordered(names: Sequence[str], primary: str, prefer_local: bool = False) -> list[str]:
    """Ordem de tentativa: o provedor escolhido primeiro; com `prefer_local`, o local passa à frente."""
    ordem = [primary] + [n for n in names if n != primary]
    if prefer_local and "local" in ordem:
        ordem.remove("local")
        ordem.insert(0, "local")
    return ordem
