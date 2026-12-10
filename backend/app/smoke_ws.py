"""Teste de ponta a ponta da sessão por WebSocket, de dentro do contêiner (sem navegador e sem microfone).

Uso:
  docker compose exec api python -m app.smoke_ws          # respostas digitadas, persona sem voz
  docker compose exec api python -m app.smoke_ws --voz    # respostas faladas (áudio gerado pelo TTS) e persona com voz
  docker compose exec api python -m app.smoke_ws --avaliar  # no fim, encerra com avaliação (padrão: só encerra)

Mostra se o texto da persona chegou em streaming, quantas frases de áudio vieram, a transcrição e as latências.
Custa poucos centavos (duas respostas numa entrevista de RH; sem --avaliar, não gera avaliação).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import sys
import time

RESPOSTAS = [
    "Sure. I'm a backend engineer with about six years of experience, mostly with Java and Spring in fintech.",
    "I led the migration of a payments service to Kafka, and I designed the retry and idempotency strategy.",
    "We cut the processing time from minutes to seconds, and incidents dropped a lot after that.",
]


async def _esperar(ws, ate: set[str], timeout: float, relatorio: dict) -> dict:
    """Lê eventos até um dos tipos em `ate`; conta tokens, áudios e guarda o resto no relatório."""
    fim = time.monotonic() + timeout
    while True:
        restante = fim - time.monotonic()
        if restante <= 0:
            raise TimeoutError(f"nenhum de {sorted(ate)} em {timeout:.0f} s")
        m = json.loads(await asyncio.wait_for(ws.recv(), restante))
        tipo = m.get("tipo")
        if tipo == "token":
            relatorio["tokens"] += 1
        elif tipo == "audio":
            relatorio["audios"] += 1
            relatorio["bytes_audio"] += len(base64.b64decode(m["dados"]))
        elif tipo == "fala":
            print(f"  persona: {m['texto']}")
        elif tipo == "transcricao":
            met = m["metricas"]
            print(f"  STT ({met['provedor']}, {met['stt_ms']} ms): {m['texto']}")
            print(f"    palavras/min {met['palavras_por_minuto']}, pausas longas {met['pausas_longas']}, "
                  f"hesitações/min {met['fillers_por_minuto']}")
        elif tipo == "latencia":
            relatorio["latencias"].append(m)
        elif tipo in ("aviso", "erro"):
            print(f"  {tipo.upper()}: {m['mensagem']}")
            relatorio[tipo + "s"].append(m["mensagem"])
        elif tipo == "sessao_falhou":
            raise RuntimeError(f"a sessão falhou (status {m.get('status')})")
        if tipo in ate:
            return m


async def _audio_da_resposta(texto: str) -> tuple[bytes, str]:
    from app.config import get_settings
    from app.voice.factory import build_tts

    s = get_settings()
    fala = await build_tts(s).synthesize(texto, s.voz_sarah, 1.0)
    return fala.audio, fala.mime


async def main(voz: bool, porta: int, temas: int, avaliar: bool) -> int:
    import websockets

    relatorio: dict = {"tokens": 0, "audios": 0, "bytes_audio": 0, "latencias": [], "avisos": [], "erros": []}
    async with websockets.connect(f"ws://localhost:{porta}/ws/entrevista", max_size=None) as ws:
        await ws.send(json.dumps({"tipo": "iniciar", "etapa": "rh", "max_temas": temas, "voz": voz}))
        sessao = await _esperar(ws, {"sessao"}, 30, relatorio)
        print(f"sessão {sessao['sessao_id']} com {sessao['persona']}")
        await _esperar(ws, {"sua_vez"}, 180, relatorio)
        for texto in RESPOSTAS[:temas]:
            print(f"  candidato: {texto}")
            if voz:
                try:
                    audio, mime = await _audio_da_resposta(texto)
                except Exception as e:  # noqa: BLE001
                    from app.voice.diagnostico import resumir_falha

                    erros = getattr(e, "errors", None)
                    motivo = resumir_falha("tts", erros) if isinstance(erros, dict) else str(e)
                    print(f"  Sem TTS para gerar a resposta falada ({motivo}). Teste com voz interrompido.")
                    await ws.send(json.dumps({"tipo": "cancelar"}))
                    return 1
                await ws.send(json.dumps({"tipo": "audio", "mime": mime, "dados": base64.b64encode(audio).decode()}))
            else:
                await ws.send(json.dumps({"tipo": "texto", "texto": texto}))
            m = await _esperar(ws, {"sua_vez", "fim"}, 180, relatorio)
            if m["tipo"] == "fim":
                break
        else:
            if avaliar:
                await ws.send(json.dumps({"tipo": "encerrar"}))
                await _esperar(ws, {"fim"}, 300, relatorio)
            else:
                await ws.send(json.dumps({"tipo": "cancelar"}))
                await _esperar(ws, {"cancelada"}, 30, relatorio)
                print("  sessão encerrada sem avaliação")

    print("\nRESULTADO")
    print(f"  pedaços de texto em streaming: {relatorio['tokens']} "
          f"({'ok' if relatorio['tokens'] > 3 else 'NÃO veio em streaming: a fala chega inteira no fim do turno'})")
    if voz:
        print(f"  frases de áudio da persona: {relatorio['audios']} ({relatorio['bytes_audio'] / 1024:.0f} KB)")
    for i, lat in enumerate(relatorio["latencias"], 1):
        print(f"  turno {i}: STT {lat['stt_ms']} ms · 1º token {lat['primeiro_token_ms']} ms · "
              f"1º áudio {lat['primeiro_audio_ms']} ms · total {lat['total_ms']} ms")
    falhou = bool(relatorio["erros"]) or (voz and relatorio["audios"] == 0)
    print("  OK" if not falhou else "  COM PROBLEMAS (veja acima)")
    return 1 if falhou else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--voz", action="store_true", help="responde com áudio gerado pelo TTS e liga a voz da persona")
    ap.add_argument("--porta", type=int, default=8000)
    ap.add_argument("--temas", type=int, default=2)
    ap.add_argument("--avaliar", action="store_true", help="encerra com avaliação (usa o modelo de avaliação)")
    args = ap.parse_args()
    sys.exit(asyncio.run(main(args.voz, args.porta, args.temas, args.avaliar)))
