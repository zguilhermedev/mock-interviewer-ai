"""STT local com o whisper-server do whisper.cpp (Vulkan na RX 580), rodando nativo no Windows.

O whisper-server espera WAV 16 kHz mono; outros formatos são convertidos com ffmpeg antes do envio.
Os timestamps por palavra do whisper.cpp são experimentais: quando não vêm, as métricas de pausa
ficam vazias.
"""

from __future__ import annotations

import asyncio

from app.voice.base import ProviderError, Transcript, Word
from app.voice.stt_groq import PROMPT_VERBATIM


async def to_wav_16k(audio: bytes) -> bytes:
    """Converte qualquer áudio para WAV 16 kHz mono com ffmpeg (instalado na imagem da API)."""
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
        "-ar", "16000", "-ac", "1", "-f", "wav", "pipe:1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    out, err = await proc.communicate(audio)
    if proc.returncode != 0:
        raise ProviderError(f"ffmpeg falhou ao converter o áudio: {err.decode(errors='ignore')[:200]}")
    return out


class WhisperCppSTT:
    name = "local"

    def __init__(self, base_url: str, timeout_s: float = 120.0) -> None:
        self._url = base_url.rstrip("/") + "/inference"
        self._timeout = timeout_s

    async def transcribe(self, audio: bytes, mime: str) -> Transcript:
        import httpx  # import tardio: os testes de parsing rodam sem httpx

        if not (mime or "").startswith(("audio/wav", "audio/x-wav")):
            audio = await to_wav_16k(audio)
        files = {"file": ("answer.wav", audio, "audio/wav")}
        data = {"temperature": "0.0", "response_format": "verbose_json", "prompt": PROMPT_VERBATIM}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                r = await client.post(self._url, data=data, files=files)
        except httpx.HTTPError as e:
            raise ProviderError(f"whisper-server indisponível em {self._url}: {e}") from e
        if r.status_code != 200:
            raise ProviderError(f"whisper-server respondeu {r.status_code}: {r.text[:200]}")
        return parse_response(r.json())


def parse_response(data: dict) -> Transcript:
    segmentos = data.get("segments") or []
    words: list[Word] = []
    for s in segmentos:
        for w in s.get("words") or []:
            texto = (w.get("word") or w.get("text") or "").strip()
            if texto:
                words.append(Word(text=texto, start=float(w.get("start", 0.0)), end=float(w.get("end", 0.0)),
                                  confidence=w.get("probability")))
    texto = (data.get("text") or " ".join((s.get("text") or "").strip() for s in segmentos)).strip()
    duracao = float(data.get("duration") or (segmentos[-1].get("end", 0.0) if segmentos else 0.0))
    return Transcript(text=texto, duration_s=duracao, provider=WhisperCppSTT.name, words=words)
