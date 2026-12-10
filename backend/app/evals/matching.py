"""Casa os erros apontados pela análise com os erros esperados do golden set. Sem dependências.

Dois erros casam quando os trechos se sobrepõem: pelo menos 60% das palavras de conteúdo do trecho menor estão
no outro (pronomes, artigos e preposições comuns não contam, senão "I teach him" casaria com "I show him").
Um erro apontado que cobre dois esperados conta para os dois (a análise pode juntar correções vizinhas).

- Precisão: dos erros apontados, quantos são erros de verdade (casam com algum esperado).
- Recall: dos erros esperados, quantos foram apontados. Como a análise aponta no máximo 8 por resposta,
  o denominador de cada resposta é limitado a 8.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

LIMIAR = 0.6
MAX_ERROS_POR_RESPOSTA = 8


def palavras(texto: str) -> list[str]:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9']+", sem_acento.replace("\u2019", "'"))


# Palavras que aparecem em quase todo trecho e fariam trechos diferentes casarem ("I teach him" x "I show him").
_COMUNS = {"i", "me", "my", "we", "our", "you", "your", "he", "him", "his", "she", "her", "it", "its", "they",
           "them", "their", "a", "an", "the", "this", "that", "these", "those", "to", "of", "in", "on", "at", "for",
           "with", "and", "or", "but", "is", "are", "was", "were", "be", "so"}


def _conteudo(texto: str) -> list[str]:
    todas = palavras(texto)
    return [w for w in todas if w not in _COMUNS] or todas


def sobreposicao(a: str, b: str) -> float:
    """Fração das palavras de conteúdo do trecho menor que aparecem no maior (contando repetições)."""
    pa, pb = _conteudo(a), _conteudo(b)
    if not pa or not pb:
        return 0.0
    menor, maior = (pa, pb) if len(pa) <= len(pb) else (pb, pa)
    resto = list(maior)
    comuns = 0
    for w in menor:
        if w in resto:
            resto.remove(w)
            comuns += 1
    return comuns / len(menor)


def casam(a: str, b: str) -> bool:
    return sobreposicao(a, b) >= LIMIAR


@dataclass
class ResultadoItem:
    chave: str
    previstos: int
    previstos_certos: int
    esperados: int
    esperados_achados: int
    denominador_recall: int
    falsos_positivos: list[dict[str, Any]] = field(default_factory=list)
    nao_achados: list[dict[str, Any]] = field(default_factory=list)


def avaliar_item(chave: str, esperados: Sequence[Mapping[str, Any]], previstos: Sequence[Mapping[str, Any]],
                 cap: int = MAX_ERROS_POR_RESPOSTA) -> ResultadoItem:
    certos = [p for p in previstos if any(casam(str(p.get("trecho", "")), str(e.get("trecho", ""))) for e in esperados)]
    achados = [e for e in esperados if any(casam(str(p.get("trecho", "")), str(e.get("trecho", ""))) for p in previstos)]
    return ResultadoItem(
        chave=chave, previstos=len(previstos), previstos_certos=len(certos), esperados=len(esperados),
        esperados_achados=min(len(achados), cap), denominador_recall=min(len(esperados), cap),
        falsos_positivos=[dict(p) for p in previstos if p not in certos],
        nao_achados=[dict(e) for e in esperados if e not in achados])


def resumir(resultados: Iterable[ResultadoItem]) -> dict[str, Any]:
    """Métricas agregadas (micro): soma tudo e divide uma vez."""
    rs = list(resultados)
    prev = sum(r.previstos for r in rs)
    certos = sum(r.previstos_certos for r in rs)
    den = sum(r.denominador_recall for r in rs)
    achados = sum(r.esperados_achados for r in rs)
    sem_erro = [r for r in rs if r.esperados == 0]
    return {
        "respostas": len(rs),
        "precisao": round(certos / prev, 3) if prev else 1.0,
        "recall": round(achados / den, 3) if den else 1.0,
        "erros_apontados": prev,
        "falsos_positivos": prev - certos,
        "erros_esperados": sum(r.esperados for r in rs),
        "respostas_sem_erro": len(sem_erro),
        "respostas_sem_erro_com_correcao": sum(1 for r in sem_erro if r.previstos > 0),
    }
