"""O que já foi conversado no tema atual, para o follow-up não repetir pergunta. Sem dependências."""

from __future__ import annotations

from collections.abc import Mapping, Sequence


def mensagens_do_tema(mensagens: Sequence[Mapping[str, str]], inicio: int) -> list[Mapping[str, str]]:
    """As falas desde a pergunta principal do tema atual (inclusive)."""
    return list(mensagens[max(0, inicio):])


def perguntas_do_tema(mensagens: Sequence[Mapping[str, str]], inicio: int) -> list[str]:
    return [m["texto"] for m in mensagens_do_tema(mensagens, inicio) if m["papel"] == "entrevistador"]


def conversa_do_tema(mensagens: Sequence[Mapping[str, str]], inicio: int) -> str:
    """Texto do tema atual no formato Interviewer/Candidate, para o prompt de decisão."""
    rotulo = {"entrevistador": "Interviewer", "candidato": "Candidate"}
    return "\n\n".join(f"{rotulo.get(m['papel'], m['papel'])}: {m['texto']}"
                       for m in mensagens_do_tema(mensagens, inicio))


def diretriz_followup(angulo: str, perguntas: Sequence[str]) -> str:
    """Instrução da persona para um follow-up: o ângulo novo e as perguntas que não podem voltar."""
    ja_feitas = "\n".join(f"- {p}" for p in perguntas) or "- (none)"
    foco = (f"Ask about this specific angle: {angulo.strip()}." if angulo.strip() else
            "Ask about something not covered yet: a specific example, the candidate's own part, the reason behind "
            "a decision, the result, or what they would do differently.")
    return ("Ask exactly ONE short follow-up question on the current topic, about one thing only: no lists of "
            "sub-questions, no \"including X, Y and Z\". " + foco + "\n"
            "Questions already asked on this topic (do NOT repeat or rephrase any of them):\n" + ja_feitas + "\n"
            "If the candidate's last answer did not address your question, say so in a few polite words first, "
            "then ask the new question.")
