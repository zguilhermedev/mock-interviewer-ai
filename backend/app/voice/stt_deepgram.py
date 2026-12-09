"""STT na nuvem com o Deepgram Nova-3 (áudio pré-gravado).

`filler_words=true` mantém "uh" e "um" na transcrição; sem ele o Deepgram os remove.
Docs: https://developers.deepgram.com/docs/filler-words
"""

from __future__ import annotations

from app.voice.base import ProviderError, Transcript, Word

URL = "https://api.deepgram.com/v1/listen"


class DeepgramSTT:
    name = "deepgram-nova-3"

    def __init__(self, api_key: str, timeout_s: float = 60.0) -> None:
        self._key = api_key
        self._timeout = timeout_s

    async def transcribe(self, audio: bytes, mime: str) -> Transcript:
        import httpx  # import tardio: os testes de parsing rodam sem httpx

        params = {
            "model": "nova-3",
            "language": "en",
            "filler_words": "true",
            "punctuate": "true",
            "smart_format": "false",
        }
        headers = {"Authorization": f"Token {self._key}", "Content-Type": mime or "audio/webm"}
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.post(URL, params=params, headers=headers, content=audio)
        if r.status_code != 200:
            raise ProviderError(f"Deepgram respondeu {r.status_code}: {r.text[:200]}")
        return parse_response(r.json())


def parse_response(data: dict) -> Transcript:
    try:
        alt = data["results"]["channels"][0]["alternatives"][0]
    except (KeyError, IndexError) as e:
        raise ProviderError(f"Resposta do Deepgram sem transcrição: {e}") from e
    words = [
        Word(
            text=w.get("punctuated_word") or w.get("word", ""),
            start=float(w.get("start", 0.0)),
            end=float(w.get("end", 0.0)),
            confidence=w.get("confidence"),
        )
        for w in alt.get("words", [])
    ]
    duracao = float(data.get("metadata", {}).get("duration") or (words[-1].end if words else 0.0))
    return Transcript(text=alt.get("transcript", ""), duration_s=duracao, provider=DeepgramSTT.name, words=words)
