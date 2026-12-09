"""Corta o texto da persona em frases, para o TTS começar a falar antes do LLM terminar."""

from __future__ import annotations

import re

# Abreviações comuns em inglês que terminam em ponto e não encerram a frase.
_ABREVIACOES = {"mr", "mrs", "ms", "dr", "prof", "sr", "jr", "vs", "etc", "e.g", "i.e", "approx", "inc", "ltd"}
_FIM = re.compile(r"([.!?]+)([\"')\]]*)(\s+)")


def _termina_em_abreviacao(trecho: str) -> bool:
    palavra = trecho.rstrip(".").split()[-1].lower() if trecho.strip() else ""
    return palavra in _ABREVIACOES


class SentenceBuffer:
    """Recebe pedaços de texto (tokens do LLM) e devolve as frases completas assim que fecham."""

    def __init__(self, min_chars: int = 12) -> None:
        self._buf = ""
        self._min = min_chars

    def feed(self, chunk: str) -> list[str]:
        self._buf += chunk
        frases: list[str] = []
        inicio = 0
        for m in _FIM.finditer(self._buf):
            fim = m.end(2)
            candidata = self._buf[inicio:fim].strip()
            if len(candidata) < self._min or _termina_em_abreviacao(self._buf[inicio : m.start(1) + 1]):
                continue
            frases.append(candidata)
            inicio = m.end(3)
        self._buf = self._buf[inicio:]
        return frases

    def flush(self) -> str | None:
        resto = self._buf.strip()
        self._buf = ""
        return resto or None


def split_sentences(texto: str) -> list[str]:
    buf = SentenceBuffer()
    frases = buf.feed(texto + " ")
    resto = buf.flush()
    return frases + ([resto] if resto else [])
