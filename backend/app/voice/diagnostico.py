"""Traduz as falhas dos provedores de voz para uma frase curta que diz o que fazer. Sem dependências."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

Tipo = Literal["tts", "stt"]


def nome_amigavel(provedor: str, tipo: Tipo) -> str:
    if provedor.startswith("deepinfra"):
        return "DeepInfra"
    if provedor.startswith("deepgram"):
        return "Deepgram"
    if provedor.startswith("groq"):
        return "Groq"
    if provedor == "local":
        return "Kokoro local" if tipo == "tts" else "whisper-server local"
    return provedor


def motivo(erro: str) -> str:
    """O motivo provável de uma falha, pelo texto do erro."""
    e = erro.lower()
    if "402" in e or "balance" in e or "insufficient" in e or "quota" in e:
        return "sem saldo na conta"
    if "401" in e or "403" in e or "unauthorized" in e or "invalid api key" in e:
        return "chave recusada"
    if "429" in e or "rate limit" in e:
        return "limite de uso atingido"
    if "indisponível em" in e or "connect" in e or "connection" in e or "name or service" in e:
        return "desligado ou fora do ar"
    if "timeout" in e or "timed out" in e:
        return "não respondeu a tempo"
    return erro[:80]


def resumir_falha(tipo: Tipo, erros: Mapping[str, str]) -> str:
    """Ex.: "DeepInfra: sem saldo na conta; Kokoro local: desligado ou fora do ar"."""
    if not erros:
        return "nenhum provedor configurado no .env"
    return "; ".join(f"{nome_amigavel(p, tipo)}: {motivo(e)}" for p, e in erros.items())
