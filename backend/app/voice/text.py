"""Corta o texto da persona em frases, para o TTS começar a falar antes do LLM terminar."""

from __future__ import annotations

import re

# Abreviações comuns em inglês que terminam em ponto e não encerram a frase.
_ABREVIACOES = {"mr", "mrs", "ms", "dr", "prof", "sr", "jr", "vs", "etc", "e.g", "i.e", "approx", "inc", "ltd"}
_FIM = re.compile(r"([.!?]+)([\"')\]]*)(\s+)")


def _termina_em_abreviacao(trecho: str) -> bool:
    palavra = trecho.rstrip(".").split()[-1].lower() if trecho.strip() else ""
    return palavra in _ABREVIACOES


_PAUSA = re.compile(r"([,;:]|\s[-\u2013\u2014])(\s+)")
MIN_PALAVRAS_PAUSA = 3


class SentenceBuffer:
    """Recebe pedaços de texto (tokens do LLM) e devolve os trechos para o TTS assim que fecham.

    Por padrão, um trecho é uma frase. Com `primeira_curta`, o primeiro trecho fecha já na primeira pausa
    (vírgula, ponto e vírgula, dois-pontos, travessão) depois de 3 palavras: a persona começa a falar antes.
    Com `max_chars`, uma frase comprida é cortada na última pausa antes do limite, para o TTS não demorar.
    """

    def __init__(self, min_chars: int = 12, primeira_curta: bool = False, max_chars: int | None = None) -> None:
        self._buf = ""
        self._min = min_chars
        self._primeira_curta = primeira_curta
        self._max = max_chars
        self._emitiu = False

    def _fim_de_frase(self) -> tuple[int, int] | None:
        """(fim do texto, início do resto) da primeira frase completa do buffer."""
        minimo = 6 if (self._primeira_curta and not self._emitiu) else self._min
        for m in _FIM.finditer(self._buf):
            candidata = self._buf[: m.end(2)].strip()
            if len(candidata) < minimo or _termina_em_abreviacao(self._buf[: m.start(1) + 1]):
                continue
            return m.end(2), m.end(3)
        return None

    def _pausa(self, ate: int, ultima: bool) -> tuple[int, int] | None:
        """Uma pausa antes de `ate` com pelo menos 3 palavras antes dela (a primeira ou a última)."""
        achadas = [m for m in _PAUSA.finditer(self._buf[: ate + 1])
                   if m.end(1) <= ate and len(self._buf[: m.start(1)].split()) >= MIN_PALAVRAS_PAUSA]
        if not achadas:
            return None
        m = achadas[-1] if ultima else achadas[0]
        return m.end(1), m.end(2)

    def _proximo(self) -> str | None:
        frase = self._fim_de_frase()
        corte: tuple[int, int] | None = None
        if self._primeira_curta and not self._emitiu:
            corte = self._pausa(frase[0] if frase else len(self._buf), ultima=False)
            if corte and frase and corte[0] >= frase[0]:
                corte = None
        if corte is None and self._max:
            limite = frase[0] if frase else len(self._buf)
            if limite > self._max:
                corte = self._pausa(self._max, ultima=True)
        if corte is None:
            corte = frase
        if corte is None:
            return None
        trecho = self._buf[: corte[0]].strip()
        self._buf = self._buf[corte[1]:]
        return trecho or None

    def feed(self, chunk: str) -> list[str]:
        self._buf += chunk
        trechos: list[str] = []
        while (t := self._proximo()) is not None:
            trechos.append(t)
            self._emitiu = True
        return trechos

    def flush(self) -> str | None:
        resto = self._buf.strip()
        self._buf = ""
        return resto or None


def split_sentences(texto: str) -> list[str]:
    buf = SentenceBuffer()
    frases = buf.feed(texto + " ")
    resto = buf.flush()
    return frases + ([resto] if resto else [])
