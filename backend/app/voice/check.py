"""Teste rápido da voz: sintetiza uma frase e transcreve o áudio de volta, em cada provedor configurado.

Uso: docker compose run --rm api python -m app.voice.check
"""

from __future__ import annotations

import asyncio
import time

from app.budget.pricing import Pricing
from app.config import get_settings
from app.voice.factory import available_stt, available_tts

FRASE = "Hi Guilherme, thanks for joining today. Could you tell me about a project you're proud of?"


async def main() -> None:
    s = get_settings()
    precos = Pricing.load(s.config_dir / "precos.yaml")
    audio: bytes | None = None
    mime = "audio/mpeg"

    tts = available_tts(s)
    if not tts:
        print("TTS: nenhum provedor configurado (DEEPINFRA_API_KEY ou KOKORO_BASE_URL).")
    for nome, prov in tts.items():
        t0 = time.perf_counter()
        try:
            fala = await prov.synthesize(FRASE, s.voz_david, s.voz_velocidade)
            custo = precos.tts_cost(prov.name, fala.characters)
            print(f"TTS {nome}: ok, {len(fala.audio) / 1024:.0f} KB em {time.perf_counter() - t0:.1f} s, "
                  f"custo US$ {custo:.5f}")
            audio, mime = audio or fala.audio, fala.mime
        except Exception as e:  # noqa: BLE001
            print(f"TTS {nome}: FALHOU ({e})")

    if audio is None:
        print("STT: sem áudio para testar (nenhum TTS funcionou).")
        return
    stt = available_stt(s)
    for nome, sprov in stt.items():
        t0 = time.perf_counter()
        try:
            tr = await sprov.transcribe(audio, mime)
            custo = precos.stt_cost(sprov.name, tr.duration_s)
            print(f"STT {nome}: ok em {time.perf_counter() - t0:.1f} s, {len(tr.words)} palavras com tempo, "
                  f"custo US$ {custo:.5f}\n    \"{tr.text}\"")
        except Exception as e:  # noqa: BLE001
            print(f"STT {nome}: FALHOU ({e})")


if __name__ == "__main__":
    asyncio.run(main())
