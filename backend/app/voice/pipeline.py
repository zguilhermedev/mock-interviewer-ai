"""Voz de uma sessão: transcreve a resposta (com métricas e custo) e sintetiza as falas da persona.

Falha de voz nunca derruba a entrevista: sem STT, o candidato responde por texto; sem TTS, a fala vai só em texto.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime

from app.budget.guard import prefer_local_voice
from app.budget.pricing import Pricing
from app.config import Settings
from app.usage import UsageRecorder
from app.voice.base import ProviderError, Speech, Transcript
from app.voice.factory import build_stt, build_tts
from app.voice.metrics import Fluency, fluency

log = logging.getLogger(__name__)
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
            return None
        try:
            custo = self._pricing.tts_cost(fala.provider, fala.characters)
        except KeyError:
            custo = 0.0
        await self._usage.record(operacao="tts", provedor=fala.provider, quantidade=fala.characters,
                                 unidade="caracteres", custo_usd=custo, sessao_id=sessao_id)
        return fala
