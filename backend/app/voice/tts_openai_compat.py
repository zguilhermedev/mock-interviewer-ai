"""TTS por qualquer endpoint compatível com /v1/audio/speech da OpenAI.

Serve para os dois modos do Kokoro:
- local: Kokoro-FastAPI (http://host.docker.internal:8880/v1, modelo "kokoro");
- nuvem: DeepInfra (https://api.deepinfra.com/v1, modelo "hexgrad/Kokoro-82M"; docs.deepinfra.com, Openai Audio Speech).
"""

from __future__ import annotations

import base64

from app.voice.base import ProviderError, Speech


def audio_da_resposta(content_type: str, content: bytes) -> tuple[bytes, str]:
    """Áudio e mime da resposta. Aceita o corpo binário (o normal) ou um JSON com o áudio em base64."""
    tipo = content_type.split(";")[0].strip().lower()
    if tipo == "application/json":
        import json

        dados = json.loads(content)
        bruto = dados.get("audio") if isinstance(dados, dict) else None
        if not isinstance(bruto, str) or not bruto:
            raise ProviderError(f"resposta JSON sem áudio: {content[:200]!r}")
        if bruto.startswith("data:"):
            cabecalho, bruto = bruto.split(",", 1)
            mime = cabecalho[5:].split(";")[0] or "audio/mpeg"
        else:
            mime = "audio/mpeg"
        return base64.b64decode(bruto), mime
    return content, tipo if tipo.startswith("audio/") else "audio/mpeg"


class OpenAICompatibleTTS:
    def __init__(self, name: str, base_url: str, model: str, api_key: str | None = None,
                 timeout_s: float = 60.0, formato: str = "mp3") -> None:
        self.name = name
        self._formato = formato  # wav no Kokoro local: sai uns 0,3 s mais rápido que mp3 (sem codificar)
        self._url = base_url.rstrip("/") + "/audio/speech"
        self._model = model
        self._key = api_key
        self._timeout = timeout_s

    async def synthesize(self, text: str, voice: str, speed: float = 1.0) -> Speech:
        import httpx  # import tardio: os testes de parsing rodam sem httpx

        headers = {"Content-Type": "application/json"}
        if self._key:
            headers["Authorization"] = f"Bearer {self._key}"
        body = {"model": self._model, "input": text, "voice": voice, "speed": speed, "response_format": self._formato}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                r = await client.post(self._url, headers=headers, json=body)
        except httpx.HTTPError as e:
            raise ProviderError(f"TTS {self.name} indisponível em {self._url}: {e}") from e
        if r.status_code != 200 or not r.content:
            raise ProviderError(f"TTS {self.name} respondeu {r.status_code}: {r.text[:200]}")
        audio, mime = audio_da_resposta(r.headers.get("content-type", ""), r.content)
        return Speech(audio=audio, mime=mime, characters=len(text), provider=self.name)
