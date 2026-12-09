"""TTS por qualquer endpoint compatível com /v1/audio/speech da OpenAI.

Serve para os dois modos do Kokoro:
- local: Kokoro-FastAPI (http://host.docker.internal:8880/v1, modelo "kokoro");
- nuvem: DeepInfra (https://api.deepinfra.com/v1/openai, modelo "hexgrad/Kokoro-82M").
"""

from __future__ import annotations

from app.voice.base import ProviderError, Speech


class OpenAICompatibleTTS:
    def __init__(self, name: str, base_url: str, model: str, api_key: str | None = None,
                 timeout_s: float = 60.0) -> None:
        self.name = name
        self._url = base_url.rstrip("/") + "/audio/speech"
        self._model = model
        self._key = api_key
        self._timeout = timeout_s

    async def synthesize(self, text: str, voice: str, speed: float = 1.0) -> Speech:
        import httpx  # import tardio: os testes de parsing rodam sem httpx

        headers = {"Content-Type": "application/json"}
        if self._key:
            headers["Authorization"] = f"Bearer {self._key}"
        body = {"model": self._model, "input": text, "voice": voice, "speed": speed, "response_format": "mp3"}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                r = await client.post(self._url, headers=headers, json=body)
        except httpx.HTTPError as e:
            raise ProviderError(f"TTS {self.name} indisponível em {self._url}: {e}") from e
        if r.status_code != 200 or not r.content:
            raise ProviderError(f"TTS {self.name} respondeu {r.status_code}: {r.text[:200]}")
        return Speech(audio=r.content, mime=r.headers.get("content-type", "audio/mpeg"),
                      characters=len(text), provider=self.name)
