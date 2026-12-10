"""Voz de uma sessão: transcreve a resposta (com métricas e custo) e sintetiza as falas da persona.

Falha de voz nunca derruba a entrevista: sem STT, o candidato responde por texto; sem TTS, a fala vai só em texto.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.budget.guard import prefer_local_voice
from app.budget.pricing import Pricing
from app.config import Settings
from app.usage import UsageRecorder
from app.voice.base import ProviderError, Speech, Transcript
from app.voice.diagnostico import motivo, nome_amigavel, resumir_falha
from app.voice.factory import available_stt, available_tts, build_stt, build_tts
from app.voice.fallback import AllProvidersFailedError
from app.voice.metrics import Fluency, fluency

log = logging.getLogger(__name__)
TESTE_VALIDO_S = 60  # o resultado do teste de voz fica guardado por um minuto
_EXTENSAO = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/wav": "wav", "audio/mpeg": "mp3", "audio/mp4": "m4a"}


@dataclass(frozen=True)
class RespostaFalada:
    transcript: Transcript
    fluency: Fluency
    audio_path: str | None
    stt_ms: int


class VoicePipeline:
    def __init__(self, settings: Settings, pricing: Pricing, usage: UsageRecorder) -> None:
        self._s = settings
        self._pricing = pricing
        self._usage = usage
        self.ultima_falha_tts: str | None = None  # motivo da última falha, para o aviso na tela
        self._teste: tuple[float, dict[str, Any]] | None = None

    @property
    def sintese_sequencial(self) -> bool:
        """Kokoro na CPU: uma frase por vez, para a primeira não dividir a CPU com as seguintes."""
        return self._s.tts_provider == "local"

    def voice_for(self, persona: str) -> str:
        return {"emma": self._s.voz_emma, "david": self._s.voz_david, "sarah": self._s.voz_sarah}.get(persona,
                                                                                                    self._s.voz_david)

    async def _prefer_local(self) -> bool:
        return prefer_local_voice(await self._usage.status())

    def _save(self, audio: bytes, mime: str, sessao_id: int) -> str | None:
        try:
            pasta = self._s.data_dir / "audio" / f"sessao_{sessao_id}"
            pasta.mkdir(parents=True, exist_ok=True)
            ext = _EXTENSAO.get(mime.split(";")[0].strip(), "webm")
            caminho = pasta / f"{datetime.now():%Y%m%d-%H%M%S-%f}.{ext}"
            caminho.write_bytes(audio)
            return str(caminho.relative_to(self._s.data_dir))
        except OSError as e:
            log.warning("Não deu para salvar o áudio da sessão %s: %s", sessao_id, e)
            return None

    async def transcribe(self, audio: bytes, mime: str, sessao_id: int) -> RespostaFalada:
        stt = build_stt(self._s, await self._prefer_local())
        t0 = time.perf_counter()
        tr = await stt.transcribe(audio, mime)
        stt_ms = int((time.perf_counter() - t0) * 1000)
        try:
            custo = self._pricing.stt_cost(tr.provider, tr.duration_s)
        except KeyError:
            log.error("STT %s sem preço em precos.yaml; custo zero", tr.provider)
            custo = 0.0
        await self._usage.record(operacao="stt", provedor=tr.provider, quantidade=tr.duration_s, unidade="segundos",
                                 custo_usd=custo, sessao_id=sessao_id, detalhes={"ms": stt_ms})
        return RespostaFalada(transcript=tr, fluency=fluency(tr), audio_path=self._save(audio, mime, sessao_id),
                              stt_ms=stt_ms)

    async def speak(self, text: str, persona: str, sessao_id: int) -> Speech | None:
        try:
            tts = build_tts(self._s, await self._prefer_local())
            fala = await tts.synthesize(text, self.voice_for(persona), self._s.voz_velocidade)
        except ProviderError as e:
            log.warning("TTS indisponível: %s", e)
            self.ultima_falha_tts = resumir_falha("tts", e.errors) if isinstance(e, AllProvidersFailedError) \
                else motivo(str(e))
            return None
        self.ultima_falha_tts = None
        try:
            custo = self._pricing.tts_cost(fala.provider, fala.characters)
        except KeyError:
            custo = 0.0
        await self._usage.record(operacao="tts", provedor=fala.provider, quantidade=fala.characters,
                                 unidade="caracteres", custo_usd=custo, sessao_id=sessao_id)
        return fala

    async def testar(self, forcar: bool = False) -> dict[str, Any]:
        """Testa cada provedor de voz de verdade (uma frase curta no TTS; chave ou servidor no STT).

        Custa uma fração de centavo; o resultado fica guardado por um minuto.
        """
        if not forcar and self._teste and time.monotonic() - self._teste[0] < TESTE_VALIDO_S:
            return self._teste[1]
        tts_res, stt_res = await asyncio.gather(
            asyncio.gather(*(self._testar_tts(n, p) for n, p in available_tts(self._s).items())),
            asyncio.gather(*(self._testar_stt(n) for n in available_stt(self._s))))
        resultado = {"tts": list(tts_res), "stt": list(stt_res),
                     "tts_ok": any(r["ok"] for r in tts_res), "stt_ok": any(r["ok"] for r in stt_res)}
        self._teste = (time.monotonic(), resultado)
        return resultado

    async def _testar_tts(self, nome: str, prov: Any) -> dict[str, Any]:
        rotulo = nome_amigavel(prov.name, "tts")
        try:
            fala = await asyncio.wait_for(prov.synthesize("Ready.", self._s.voz_emma, 1.0), 10)
        except Exception as e:  # noqa: BLE001
            return {"provedor": nome, "nome": rotulo, "ok": False, "detalhe": motivo(str(e) or type(e).__name__)}
        try:
            custo = self._pricing.tts_cost(fala.provider, fala.characters)
        except KeyError:
            custo = 0.0
        await self._usage.record(operacao="tts", provedor=fala.provider, quantidade=fala.characters,
                                 unidade="caracteres", custo_usd=custo, detalhes={"teste": True})
        return {"provedor": nome, "nome": rotulo, "ok": True, "detalhe": "respondeu"}

    async def _testar_stt(self, nome: str) -> dict[str, Any]:
        """Sem gastar áudio: a chave é conferida numa rota gratuita do provedor; o local, pelo servidor no ar."""
        import httpx

        s = self._s
        alvo = {"deepgram": ("https://api.deepgram.com/v1/projects", {"Authorization": f"Token {s.deepgram_api_key}"}),
                "groq": ("https://api.groq.com/openai/v1/models", {"Authorization": f"Bearer {s.groq_api_key}"}),
                "local": (s.whisper_server_url, {})}.get(nome)
        rotulo = nome_amigavel("local" if nome == "local" else nome, "stt")
        if alvo is None:
            return {"provedor": nome, "nome": rotulo, "ok": True, "detalhe": "configurado (não testado)"}
        try:
            async with httpx.AsyncClient(timeout=4) as client:
                r = await client.get(alvo[0], headers=alvo[1])
        except httpx.HTTPError as e:
            return {"provedor": nome, "nome": rotulo, "ok": False, "detalhe": motivo(f"connection {e}")}
        if nome != "local" and r.status_code >= 400:
            return {"provedor": nome, "nome": rotulo, "ok": False, "detalhe": motivo(f"{r.status_code} {r.text[:120]}")}
        return {"provedor": nome, "nome": rotulo, "ok": True, "detalhe": "respondeu"}
