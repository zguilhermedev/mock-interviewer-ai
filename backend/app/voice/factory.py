"""Monta as cadeias de STT e TTS a partir do .env, só com os provedores que têm credencial."""

from __future__ import annotations

from app.config import Settings
from app.voice.base import SpeechToText, TextToSpeech
from app.voice.fallback import FallbackSTT, FallbackTTS, ordered
from app.voice.stt_deepgram import DeepgramSTT
from app.voice.stt_groq import GroqSTT
from app.voice.stt_whispercpp import WhisperCppSTT
from app.voice.tts_openai_compat import OpenAICompatibleTTS


def available_stt(s: Settings) -> dict[str, SpeechToText]:
    provs: dict[str, SpeechToText] = {}
    if s.deepgram_api_key:
        provs["deepgram"] = DeepgramSTT(s.deepgram_api_key)
    if s.groq_api_key:
        provs["groq"] = GroqSTT(s.groq_api_key)
    if s.whisper_server_url:
        provs["local"] = WhisperCppSTT(s.whisper_server_url)
    return provs


def available_tts(s: Settings) -> dict[str, TextToSpeech]:
    provs: dict[str, TextToSpeech] = {}
    if s.deepinfra_api_key:
        provs["deepinfra"] = OpenAICompatibleTTS(
            "deepinfra-kokoro", s.deepinfra_tts_base_url, s.deepinfra_tts_model, s.deepinfra_api_key)
    if s.kokoro_base_url:
        provs["local"] = OpenAICompatibleTTS("local", s.kokoro_base_url, "kokoro", formato="wav")
    return provs


def build_stt(s: Settings, prefer_local: bool = False) -> FallbackSTT:
    provs = available_stt(s)
    return FallbackSTT([provs[n] for n in ordered(list(provs), s.stt_provider, prefer_local) if n in provs])


def build_tts(s: Settings, prefer_local: bool = False) -> FallbackTTS:
    provs = available_tts(s)
    return FallbackTTS([provs[n] for n in ordered(list(provs), s.tts_provider, prefer_local) if n in provs])
