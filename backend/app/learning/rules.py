"""Regras puras do aprendizado: juntar os erros das análises, escolher quais viram cartão e montar o cartão.

Sem banco e sem LLM, para testar direto.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

MAX_CARTOES_POR_SESSAO = 8
LIMITE_REGRA = 300


@dataclass(frozen=True)
class ErroColetado:
    """Um erro apontado pela análise de uma resposta."""

    turno_id: int | None
    tipo: str
    trecho: str
    correcao: str
    explicacao: str


@dataclass(frozen=True)
class RegraExistente:
    id: int
    tipo: str
    regra: str
    vezes: int


def normalizar(texto: str) -> str:
    """Minúsculas, sem acento, sem pontuação e com espaços simples: base para comparar regras e trechos."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", sem_acento.lower())).strip()


def coletar_erros(analises: Iterable[tuple[int | None, Mapping[str, Any] | None]]) -> list[ErroColetado]:
    """Achata os erros de todas as respostas, na ordem, sem repetir o mesmo trecho com a mesma correção."""
    vistos: set[tuple[str, str]] = set()
    saida: list[ErroColetado] = []
    for turno_id, analise in analises:
        for e in (analise or {}).get("erros", []) or []:
            trecho, correcao = str(e.get("trecho", "")).strip(), str(e.get("correcao", "")).strip()
            if not trecho or not correcao or normalizar(trecho) == normalizar(correcao):
                continue
            chave = (normalizar(trecho), normalizar(correcao))
            if chave in vistos:
                continue
            vistos.add(chave)
            saida.append(ErroColetado(turno_id=turno_id, tipo=str(e.get("tipo", "Outro")) or "Outro", trecho=trecho,
                                      correcao=correcao, explicacao=str(e.get("explicacao", "")).strip()))
    return saida


def regra_padrao(erro: ErroColetado) -> str:
    """Regra usada quando o LLM de consolidação não responde: a própria explicação da análise."""
    return (erro.explicacao or f"{erro.tipo}: {erro.correcao}")[:LIMITE_REGRA]


def casar_sem_llm(erros: list[ErroColetado], existentes: list[RegraExistente]) -> list[tuple[int | None, str]]:
    """Para cada erro novo: (id da regra existente igual, ou None; texto da regra). Só casa texto idêntico."""
    por_chave = {(normalizar(r.tipo), normalizar(r.regra)): r.id for r in existentes}
    saida: list[tuple[int | None, str]] = []
    for e in erros:
        regra = regra_padrao(e)
        saida.append((por_chave.get((normalizar(e.tipo), normalizar(regra))), regra))
    return saida


def escolher_para_cartao(candidatos: list[tuple[str, bool]], limite: int = MAX_CARTOES_POR_SESSAO) -> list[str]:
    """Escolhe quais regras ganham cartão novo nesta sessão.

    `candidatos`: (chave da regra, já se repetiu antes?) na ordem de importância da análise.
    Reincidentes primeiro, depois as demais; no máximo `limite`, sem repetir chave.
    """
    ordem = [c for c, rep in candidatos if rep] + [c for c, rep in candidatos if not rep]
    escolhidas: list[str] = []
    for chave in ordem:
        if chave not in escolhidas:
            escolhidas.append(chave)
        if len(escolhidas) >= limite:
            break
    return escolhidas


def conteudo_cartao(tipo: str, regra: str, errado: str, certo: str) -> dict[str, Any]:
    """Campos do cartão de inglês: a frase errada para corrigir, a correção como resposta e a regra como ponto."""
    return {"tipo": "ingles", "tema": tipo[:120], "pergunta": f'Corrija para inglês natural: "{errado}"',
            "modelo": certo, "pontos": [regra]}
