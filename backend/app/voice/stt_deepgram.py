"""STT na nuvem com o Deepgram Nova-3 (áudio pré-gravado).

`filler_words=true` mantém "uh" e "um" na transcrição; sem ele o Deepgram os remove.
Docs: https://developers.deepgram.com/docs/filler-words

Com termos técnicos, cada um vai num parâmetro `keyterm` (Keyterm Prompting do Nova-3, add-on pago por minuto):
https://developers.deepgram.com/docs/keyterm
"""

from __future__ import annotations

from app.voice.base import ProviderError, Transcript, Word

URL = "https://api.deepgram.com/v1/listen"
MAX_TERMOS = 100


class DeepgramSTT:
    def __init__(self, api_key: str, timeout_s: float = 60.0, termos: list[str] | None = None) -> None:
        self._key = api_key
        self._timeout = timeout_s
        self._termos = (termos or [])[:MAX_TERMOS]
        # O nome muda com os termos porque o preço muda (ver config/precos.yaml).
        self.name = "deepgram-nova-3-keyterm" if self._termos else "deepgram-nova-3"

    async def transcribe(self, audio: bytes, mime: str) -> Transcript:
        import httpx  # import tardio: os testes de parsing rodam sem httpx

        params: list[tuple[str, str]] = [
            ("model", "nova-3"),
            ("language", "en"),
            ("filler_words", "true"),
            ("punctuate", "true"),
            ("smart_format", "false"),
            *(("keyterm", t) for t in self._termos),
        ]
        headers = {"Authorization": f"Token {self._key}", "Content-Type": mime or "audio/webm"}
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.post(URL, params=params, headers=headers, content=audio)
        if r.status_code != 200:
            raise ProviderError(f"Deepgram respondeu {r.status_code}: {r.text[:200]}")
        return parse_response(r.json(), self.name)


def parse_response(data: dict, provider: str = "deepgram-nova-3") -> Transcript:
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
    return Transcript(text=alt.get("transcript", ""), duration_s=duracao, provider=provider, words=words)
