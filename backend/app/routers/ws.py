"""Sessão de entrevista por WebSocket: push-to-talk, transcrição, persona em streaming e voz frase a frase.

Protocolo (JSON em cada mensagem, campo "tipo"); o mesmo texto está em docs/arquitetura.md.

Navegador -> servidor
  iniciar   {"etapa": "rh"|"tecnica"|"final", "max_temas": 5, "voz": true}
  retomar   {"sessao_id": 12, "voz": true}                 volta a uma sessão ativa (aba fechada no meio)
  audio     {"mime": "audio/webm", "dados": "<base64>"}     resposta gravada no push-to-talk
  texto     {"texto": "..."}                                resposta digitada
  encerrar  {}                                              encerra e gera a avaliação (LLM)
  cancelar  {}                                              só encerra: sem avaliação, sem custo
  voz       {"ligada": false}                               liga ou desliga a voz da persona nesta conexão
  ping      {}

Servidor -> navegador
  sessao       {"sessao_id": 1, "persona": "emma", "etapa": "rh"}
  historico    {"mensagens": [{"papel", "texto"}]}           só no retomar
  status       {"estado": "pensando"|"transcrevendo"}
  transcricao  {"texto": "...", "metricas": {...}}         o que o STT entendeu da resposta
  token        {"texto": "..."}                             texto da persona chegando
  audio        {"seq": 1, "mime": "audio/mpeg", "dados": "<base64>"}   uma frase falada, na ordem
  fala         {"texto": "..."}                             fala completa da persona
  sua_vez      {}                                           pode responder
  latencia     {"stt_ms", "primeiro_token_ms", "primeiro_audio_ms", "total_ms"}
  avaliacao    {"md": "..."} e depois fim {}
  cancelada    {"sessao_id": 1}                             resposta ao cancelar
  voz          {"ligada": true}                             resposta ao voz
  aviso        {"codigo": "tts", "mensagem": "..."}         ex.: voz indisponível, segue só em texto
  erro         {"mensagem": "..."}                          seguido de sua_vez (dá para seguir) ou de
  sessao_falhou {"status": "erro"|"encerrada"}              (a sessão acabou; comece outra)
"""

from __future__ import annotations

import base64
import binascii
import logging
import time
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.container import Container
from app.interview.service import PERSONA_POR_ETAPA, SessionClosedError, SessionNotFoundError, TurnResult
from app.llm import BudgetExceededError, MissingKeyError
from app.models import LatenciaTurno, Sessao, Turno
from app.voice.base import ProviderError
from app.voice.pipeline import RespostaFalada, VoicePipeline
from app.voice.streaming import Canal, FalaEmStreaming, ms_desde

router = APIRouter()
log = logging.getLogger(__name__)
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # em base64 fica abaixo dos 16 MiB por mensagem do uvicorn


class _SocketSeguro:
    """Depois que o navegador fecha, os envios viram no-op: o grafo termina o turno e o estado fica salvo."""

    def __init__(self, ws: WebSocket) -> None:
        self._ws = ws
        self.fechado = False

    async def send_json(self, data: Any) -> None:
        if self.fechado:
            return
        try:
            await self._ws.send_json(data)
        except (WebSocketDisconnect, RuntimeError):
            self.fechado = True


def _falas_da_persona(r: TurnResult) -> list[str]:
    return [m["texto"] for m in r.mensagens if m["papel"] == "entrevistador"]


async def _enviar_resultado(canal: Canal, resultado: TurnResult) -> None:
    for texto in _falas_da_persona(resultado):
        await canal.send("fala", texto=texto)
    if resultado.encerrada:
        await canal.send("avaliacao", md=resultado.avaliacao_md or "")
        await canal.send("fim")
    else:
        await canal.send("sua_vez")


async def _gravar_latencia(c: Container, sessao_id: int, falada: RespostaFalada | None, fala: FalaEmStreaming,
                           total_ms: int) -> dict[str, int | None]:
    dados = {"stt_ms": falada.stt_ms if falada else None, "primeiro_token_ms": fala.primeiro_token_ms,
             "primeiro_audio_ms": fala.primeiro_audio_ms, "total_ms": total_ms}
    try:
        async with c.sm() as db:
            db.add(LatenciaTurno(sessao_id=sessao_id, provedor_stt=falada.transcript.provider if falada else None,
                                 provedor_tts=fala.provedor_tts, **dados))
            await db.commit()
    except Exception:  # noqa: BLE001
        log.exception("Não deu para gravar a latência")
    return dados


async def _transcrever(canal: Canal, voz: VoicePipeline, msg: dict, sessao_id: int) -> RespostaFalada | None:
    """Decodifica e transcreve o áudio; em qualquer problema avisa o navegador e devolve None."""
    try:
        audio = base64.b64decode(msg.get("dados", ""), validate=True)
    except (binascii.Error, ValueError):
        await canal.send("erro", mensagem="Áudio inválido.")
        return None
    if not audio or len(audio) > MAX_AUDIO_BYTES:
        await canal.send("erro", mensagem="Áudio vazio ou grande demais (limite de 10 MB).")
        return None
    await canal.send("status", estado="transcrevendo")
    try:
        falada = await voz.transcribe(audio, str(msg.get("mime", "audio/webm")), sessao_id)
    except ProviderError as e:
        await canal.send("erro", mensagem=f"Não consegui transcrever ({e}). Tente de novo ou responda por texto.")
        return None
    if not falada.transcript.text.strip():
        await canal.send("erro", mensagem="Não captei nenhuma fala. Segure a tecla (ou o botão) enquanto fala.")
        return None
    f = falada.fluency
    await canal.send("transcricao", texto=falada.transcript.text.strip(), metricas={
        "duracao_s": round(falada.transcript.duration_s, 1), "palavras_por_minuto": f.words_per_minute,
        "pausas_longas": f.long_pauses, "fillers_por_minuto": f.fillers_per_minute,
        "provedor": falada.transcript.provider, "stt_ms": falada.stt_ms})
    return falada


async def _retomar(c: Container, canal: Canal, sessao_id: int) -> str | None:
    """Reabre uma sessão ativa: manda as falas já gravadas e devolve a persona (None se não der)."""
    async with c.sm() as db:
        sessao = await db.get(Sessao, sessao_id)
        if sessao is None or sessao.status != "ativa":
            await canal.send("erro", mensagem=f"Sessão {sessao_id} não está ativa; comece outra.")
            return None
        turnos = (await db.scalars(select(Turno).where(Turno.sessao_id == sessao_id).order_by(Turno.ordem))).all()
    persona = sessao.persona or "david"
    await canal.send("sessao", sessao_id=sessao_id, persona=persona, etapa=sessao.etapa)
    await canal.send("historico", mensagens=[{"papel": t.falante, "texto": t.texto} for t in turnos])
    await canal.send("sua_vez")
    return persona


async def _depois_do_erro(c: Container, canal: Canal, sessao_id: int | None) -> None:
    """Diz ao navegador se dá para seguir: sessão ainda ativa -> sua_vez; perdida -> sessao_falhou."""
    if sessao_id is None:
        return
    try:
        async with c.sm() as db:
            sessao = await db.get(Sessao, sessao_id)
            status = sessao.status if sessao else "erro"
    except Exception:  # noqa: BLE001
        status = "erro"
    if status == "ativa":
        await canal.send("sua_vez")
    else:
        await canal.send("sessao_falhou", status=status)


@router.websocket("/ws/entrevista")
async def entrevista(ws: WebSocket) -> None:
    await ws.accept()
    c: Container = ws.app.state.container
    canal = Canal(_SocketSeguro(ws))
    sessao_id: int | None = None
    persona = "david"
    voz: VoicePipeline | None = c.voice
    try:
        while True:
            msg = await ws.receive_json()
            tipo = msg.get("tipo")
            t0 = time.perf_counter()
            try:
                if tipo == "ping":
                    await canal.send("pong")
                elif tipo in ("iniciar", "retomar"):
                    if sessao_id is not None:
                        await canal.send("erro", mensagem="Esta conexão já tem uma sessão. Abra outra para recomeçar.")
                        continue
                    voz = c.voice if msg.get("voz", True) else None
                    if tipo == "retomar":
                        alvo = int(msg.get("sessao_id", 0))
                        if (p := await _retomar(c, canal, alvo)) is not None:
                            sessao_id, persona = alvo, p
                        continue
                    etapa = str(msg.get("etapa", "rh"))
                    if etapa not in PERSONA_POR_ETAPA:
                        await canal.send("erro", mensagem=f"Etapa inválida: {etapa}")
                        continue
                    persona = PERSONA_POR_ETAPA[etapa]
                    temas = max(2, min(8, int(msg.get("max_temas", 5))))
                    sessao_id, estado = await c.interviews.create(etapa, None, temas)
                    await canal.send("sessao", sessao_id=sessao_id, persona=persona, etapa=etapa)
                    await canal.send("status", estado="pensando")
                    fala = FalaEmStreaming(canal, voz, persona, sessao_id, t0)
                    resultado = await c.interviews.begin(sessao_id, estado, on_token=fala.on_token)
                    await fala.terminar(_falas_da_persona(resultado))
                    await _enviar_resultado(canal, resultado)
                elif tipo == "voz":
                    voz = c.voice if msg.get("ligada", True) else None
                    canal.avisos.discard("tts")
                    await canal.send("voz", ligada=voz is not None)
                elif tipo == "cancelar":
                    if sessao_id is not None:
                        await c.interviews.cancel(sessao_id)
                        await canal.send("cancelada", sessao_id=sessao_id)
                elif tipo in ("audio", "texto", "encerrar"):
                    if sessao_id is None:
                        await canal.send("erro", mensagem="Comece a sessão antes de responder.")
                        continue
                    falada: RespostaFalada | None = None
                    if tipo == "audio":
                        falada = await _transcrever(canal, c.voice, msg, sessao_id)
                        if falada is None:
                            await canal.send("sua_vez")
                            continue
                        texto = falada.transcript.text.strip()
                    elif tipo == "texto":
                        texto = str(msg.get("texto", "")).strip()
                        if not texto:
                            await canal.send("sua_vez")
                            continue
                    else:
                        texto = "end interview"
                    await canal.send("status", estado="pensando")
                    fala = FalaEmStreaming(canal, voz, persona, sessao_id, t0)
                    resultado = await c.interviews.answer(sessao_id, texto, on_token=fala.on_token, falada=falada)
                    await fala.terminar(_falas_da_persona(resultado))
                    latencia = await _gravar_latencia(c, sessao_id, falada, fala, ms_desde(t0))
                    await canal.send("latencia", **latencia)
                    await _enviar_resultado(canal, resultado)
                else:
                    await canal.send("erro", mensagem=f"Mensagem desconhecida: {tipo}")
            except (BudgetExceededError, MissingKeyError, SessionClosedError, SessionNotFoundError) as e:
                await canal.send("erro", mensagem=str(e))
                await _depois_do_erro(c, canal, sessao_id)
            except Exception as e:  # noqa: BLE001
                log.exception("Erro na sessão por WebSocket %s", sessao_id)
                await canal.send("erro", mensagem=f"{type(e).__name__}: {e}")
                await _depois_do_erro(c, canal, sessao_id)
    except WebSocketDisconnect:
        log.info("WebSocket da sessão %s fechado", sessao_id)
