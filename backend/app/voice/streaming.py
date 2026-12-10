"""Fala da persona em streaming: texto ao vivo para a tela e áudio frase a frase, na ordem.

Não depende do FastAPI: o canal é qualquer objeto com `send_json` assíncrono (o WebSocket, nos testes um falso).
"""

from __future__ import annotations

import asyncio
import base64
import logging
import time
from typing import Any, Protocol

from app.voice.base import Speech
from app.voice.text import SentenceBuffer

log = logging.getLogger(__name__)


class _Socket(Protocol):
    async def send_json(self, data: Any) -> None: ...


class _Falante(Protocol):
    async def speak(self, text: str, persona: str, sessao_id: int) -> Speech | None: ...


MAX_CHARS_TRECHO = 140  # no Kokoro de CPU, ~140 caracteres levam uns 3 s: o trecho seguinte fica pronto a tempo


def ms_desde(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)


class Canal:
    """Envia JSON uma mensagem por vez (texto e áudio saem de tarefas diferentes) e lembra avisos já dados."""

    def __init__(self, ws: _Socket) -> None:
        self._ws = ws
        self._lock = asyncio.Lock()
        self.avisos: set[str] = set()

    async def send(self, tipo: str, **dados: Any) -> None:
        async with self._lock:
            await self._ws.send_json({"tipo": tipo, **dados})

    async def avisar_uma_vez(self, chave: str, mensagem: str) -> None:
        """Avisa uma vez por problema; `chave` vai como `codigo`, para a tela tirar o aviso quando resolver."""
        if chave not in self.avisos:
            self.avisos.add(chave)
            await self.send("aviso", codigo=chave, mensagem=mensagem)


class FalaEmStreaming:
    """Recebe os tokens da persona de um turno, manda o texto ao vivo e sintetiza cada frase assim que ela fecha.

    As sínteses rodam em paralelo, mas o áudio sai na ordem das frases (seq 1, 2, 3...).
    """

    def __init__(self, canal: Canal, voz: _Falante | None, persona: str, sessao_id: int, t0: float) -> None:
        self._canal, self._voz, self._persona, self._sessao_id, self._t0 = canal, voz, persona, sessao_id, t0
        self._buf = SentenceBuffer(primeira_curta=True, max_chars=MAX_CHARS_TRECHO)
        self._limite = asyncio.Semaphore(1 if getattr(voz, "sintese_sequencial", False) else 8)
        self._fila: asyncio.Queue[asyncio.Task[Speech | None] | None] = asyncio.Queue()
        self._seq = 0
        self._sem_voz = False
        self.recebeu_tokens = False
        self.primeiro_token_ms: int | None = None
        self.primeiro_audio_ms: int | None = None
        self.provedor_tts: str | None = None
        self._consumidor = asyncio.create_task(self._consumir())

    async def on_token(self, texto: str) -> None:
        if not texto:
            return
        if self.primeiro_token_ms is None:
            self.primeiro_token_ms = ms_desde(self._t0)
        self.recebeu_tokens = True
        await self._canal.send("token", texto=texto)
        for frase in self._buf.feed(texto):
            self._enfileirar(frase)

    def _enfileirar(self, frase: str) -> None:
        if self._voz is not None and not self._sem_voz and frase.strip():
            self._fila.put_nowait(asyncio.create_task(self._sintetizar(frase)))

    async def _sintetizar(self, frase: str) -> Speech | None:
        assert self._voz is not None
        async with self._limite:
            return await self._voz.speak(frase, self._persona, self._sessao_id)

    async def _consumir(self) -> None:
        while (tarefa := await self._fila.get()) is not None:
            try:
                fala = await tarefa
            except Exception:  # noqa: BLE001 - uma frase sem voz não derruba o turno
                log.exception("Falha ao sintetizar uma frase")
                fala = None
            if fala is None:
                self._sem_voz = True  # as próximas frases deste turno nem tentam
                motivo = getattr(self._voz, "ultima_falha_tts", None)
                await self._canal.avisar_uma_vez(
                    "tts", f"A persona está sem voz{f' ({motivo})' if motivo else ''}. Dá para seguir só com o texto, "
                           "desligar a voz ou recomeçar a sessão.")
                continue
            self._canal.avisos.discard("tts")  # voltou: se cair de novo, avisa de novo
            if self.primeiro_audio_ms is None:
                self.primeiro_audio_ms = ms_desde(self._t0)
            self.provedor_tts = fala.provider
            self._seq += 1
            await self._canal.send("audio", seq=self._seq, mime=fala.mime,
                                   dados=base64.b64encode(fala.audio).decode())

    async def terminar(self, falas_da_persona: list[str]) -> None:
        """Fecha o turno. Se nada veio em streaming (ex.: modelo sem streaming), fala o texto completo agora."""
        if not self.recebeu_tokens:
            for texto in falas_da_persona:
                await self.on_token(texto + " ")
        if resto := self._buf.flush():
            self._enfileirar(resto)
        self._fila.put_nowait(None)
        await self._consumidor
