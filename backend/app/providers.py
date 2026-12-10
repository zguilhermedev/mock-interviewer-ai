"""Qual provedor atende cada modelo, e quanto raciocínio pedir aos modelos da OpenAI. Sem dependências."""

from __future__ import annotations

from typing import Literal

Provedor = Literal["anthropic", "openai"]

# Esforço de raciocínio por papel nos modelos da OpenAI (GPT-6). "none" responde mais rápido e gasta menos;
# o GPT-6.1 Sol não aceita "none", por isso planejar e avaliar usam "low" e "medium".
ESFORCO_OPENAI: dict[str, str] = {
    "persona": "none",
    "decidir": "none",
    "analise": "low",
    "planejar": "low",
    "avaliacao": "medium",
    "consolidar": "low",
    "revisao": "low",
}
# Folga de tokens de saída para o raciocínio, que a OpenAI cobra como saída e conta no limite.
FOLGA_RACIOCINIO = 8000


def provider_for(model: str) -> Provedor:
    return "anthropic" if model.startswith("claude") else "openai"


def openai_effort(papel: str) -> str | None:
    return ESFORCO_OPENAI.get(papel)


def openai_max_tokens(papel: str, max_tokens: int) -> int:
    esforco = openai_effort(papel)
    return max_tokens if esforco in (None, "none") else max_tokens + FOLGA_RACIOCINIO
