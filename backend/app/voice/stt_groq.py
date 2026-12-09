"""STT na nuvem com o Whisper Large v3 Turbo da Groq (API compatível com a da OpenAI).

Mais barato que o Deepgram, mas o Whisper tende a "limpar" a fala: o prompt com hesitações ajuda a
manter os fillers, sem garantia.
"""

from __future__ import annotations

from app.voice.base import ProviderError, Transcript, Word

URL = "https://api.groq.com/openai/v1/audio/transcriptions"
PROMPT_VERBATIM = "Umm, let me think, like, hmm... Okay, so, uh, I think we, um, we should do that."

_EXTENSAO = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/wav": "wav", "audio/x-wav": "wav", "audio/mpeg": "mp3"}


class GroqSTT:
    name = "groq-whisper-large-v3-turbo"

    def __init__(self, api_key: str, timeout_s: float = 60.0) -> None:
        self._key = api_key
        self._timeout = timeout_s

    async def transcribe(self, audio: bytes, mime: str) -> Transcript:
        import httpx  # import tardio: os testes de parsing rodam sem httpx

        ext = _EXTENSAO.get((mime or "").split(";")[0], "webm")
        files = {"file": (f"answer.{ext}", audio, mime or "audio/webm")}
        data = {
            "model": "whisper-large-v3-turbo",
            "language": "en",
            "temperature": "0",
            "response_format": "verbose_json",
            "timestamp_granularities[]": "word",
            "prompt": PROMPT_VERBATIM,
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.post(URL, headers={"Authorization": f"Bearer {self._key}"}, data=data, files=files)
        if r.status_code != 200:
            raise ProviderError(f"Groq respondeu {r.status_code}: {r.text[:200]}")
        return parse_response(r.json())


def parse_response(data: dict) -> Transcript:
    words = [
        Word(text=w.get("word", ""), start=float(w.get("start", 0.0)), end=float(w.get("end", 0.0)))
        for w in data.get("words") or []
    ]
    duracao = float(data.get("duration") or (words[-1].end if words else 0.0))
    return Transcript(text=(data.get("text") or "").strip(), duration_s=duracao, provider=GroqSTT.name, words=words)
