"""Roda os evals: a análise de inglês contra o golden set e as regras da persona nas falas gravadas.

Uso:
  docker compose exec api python -m app.evals.run               # respostas revisadas do golden set
  docker compose exec api python -m app.evals.run --todas       # inclui as ainda não revisadas
  docker compose exec api python -m app.evals.run --langsmith   # também registra um experimento no LangSmith

Custa uns centavos (uma chamada do modelo rápido por resposta). O resultado completo fica em data/evals/.
Meta da fase 2: precisão de 0,9 e recall de 0,7 na detecção de erros.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.evals.matching import ResultadoItem, avaliar_item, resumir
from app.evals.persona import checar_sessoes

log = logging.getLogger(__name__)
META = {"precisao": 0.9, "recall": 0.7}
CONCORRENCIA = 4


async def _itens(sm: Any, todas: bool) -> list[dict[str, Any]]:
    from app.models import GoldenItem, Perfil

    status = ("revisado", "pendente") if todas else ("revisado",)
    async with sm() as db:
        perfil = await db.scalar(select(Perfil).order_by(Perfil.id).limit(1))
        nivel = (perfil.nivel_alvo if perfil and perfil.nivel_alvo else "Senior")
        itens = (await db.scalars(select(GoldenItem).where(GoldenItem.status.in_(status))
                                  .order_by(GoldenItem.id))).all()
    return [{"chave": i.chave, "pergunta": i.pergunta, "resposta": i.resposta, "nivel_alvo": nivel,
             "erros_esperados": i.erros_esperados or []} for i in itens]


async def _falas_da_persona(sm: Any) -> list[dict[str, Any]]:
    from app.models import Turno

    async with sm() as db:
        turnos = (await db.scalars(select(Turno).where(Turno.falante == "entrevistador")
                                   .order_by(Turno.sessao_id, Turno.ordem))).all()
    return [{"sessao_id": t.sessao_id, "ordem": t.ordem, "texto": t.texto} for t in turnos]


def _relatorio(resultados: list[ResultadoItem], persona: dict[str, Any], modelo: str) -> dict[str, Any]:
    metricas = resumir(resultados)
    return {
        "quando": datetime.now().isoformat(timespec="seconds"), "modelo_analise": modelo, "analise": metricas,
        "meta": META, "passou": metricas["precisao"] >= META["precisao"] and metricas["recall"] >= META["recall"],
        "falsos_positivos": [{"chave": r.chave, **fp} for r in resultados for fp in r.falsos_positivos],
        "nao_achados": [{"chave": r.chave, **e} for r in resultados for e in r.nao_achados],
        "persona": persona,
    }


def _imprimir(rel: dict[str, Any]) -> None:
    a = rel["analise"]
    print(f"\nANÁLISE DE INGLÊS ({rel['modelo_analise']}), {a['respostas']} respostas")
    print(f"  precisão {a['precisao']:.2f} (meta {META['precisao']})   recall {a['recall']:.2f} (meta {META['recall']})")
    print(f"  erros apontados {a['erros_apontados']}, falsos positivos {a['falsos_positivos']}, "
          f"esperados {a['erros_esperados']}")
    print(f"  respostas sem erro que receberam correção: {a['respostas_sem_erro_com_correcao']} "
          f"de {a['respostas_sem_erro']}")
    for fp in rel["falsos_positivos"][:15]:
        print(f"  falso positivo  {fp['chave']}: {fp.get('trecho')!r} -> {fp.get('correcao')!r}")
    for e in rel["nao_achados"][:15]:
        print(f"  não achado      {e['chave']}: {e.get('trecho')!r} -> {e.get('correcao')!r}")
    p = rel["persona"]
    print(f"\nREGRAS DA PERSONA: {p['falas']} falas, {p['dentro_das_regras']:.0%} dentro das regras")
    for v in p["violacoes"][:10]:
        print(f"  sessão {v['sessao_id']}, fala {v['ordem']}: {', '.join(v['problemas'])}")
    print(f"\n{'PASSOU' if rel['passou'] else 'AINDA NÃO PASSOU'} na meta da fase 2")


async def _local(llm: Any, prompts: Any, itens: list[dict[str, Any]]) -> list[ResultadoItem]:
    from app.interview.analysis import analisar_resposta

    limite = asyncio.Semaphore(CONCORRENCIA)

    async def um(it: dict[str, Any]) -> ResultadoItem:
        async with limite:
            a = await analisar_resposta(llm, prompts, pergunta=it["pergunta"], resposta=it["resposta"],
                                        nivel_alvo=it["nivel_alvo"])
        return avaliar_item(it["chave"], it["erros_esperados"], [e.model_dump() for e in a.erros])

    return list(await asyncio.gather(*(um(it) for it in itens)))


async def _langsmith(llm: Any, prompts: Any, itens: list[dict[str, Any]], modelo: str) -> list[ResultadoItem]:
    """Mesma avaliação, como experimento no LangSmith: dataset do golden set e uma pontuação por resposta."""
    from langsmith import Client
    from langsmith.evaluation import aevaluate

    from app.interview.analysis import analisar_resposta

    client = Client()
    conteudo = json.dumps([[i["chave"], i["resposta"], i["erros_esperados"]] for i in itens], sort_keys=True)
    nome = f"mock-interviewer golden set {hashlib.sha1(conteudo.encode()).hexdigest()[:8]}"
    if not client.has_dataset(dataset_name=nome):
        ds = client.create_dataset(nome, description="Respostas com os erros de inglês esperados (golden set).")
        client.create_examples(
            inputs=[{"chave": i["chave"], "pergunta": i["pergunta"], "resposta": i["resposta"],
                     "nivel_alvo": i["nivel_alvo"]} for i in itens],
            outputs=[{"erros": i["erros_esperados"]} for i in itens], dataset_id=ds.id)

    async def alvo(inputs: dict) -> dict:
        a = await analisar_resposta(llm, prompts, pergunta=inputs["pergunta"], resposta=inputs["resposta"],
                                    nivel_alvo=inputs["nivel_alvo"])
        return {"erros": [e.model_dump() for e in a.erros]}

    def _item(inputs: dict, outputs: dict, reference_outputs: dict) -> ResultadoItem:
        return avaliar_item(inputs.get("chave", ""), reference_outputs.get("erros", []), outputs.get("erros", []))

    def precisao(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
        r = _item(inputs, outputs, reference_outputs)
        return {"key": "precisao", "score": r.previstos_certos / r.previstos if r.previstos else 1.0}

    def recall(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
        r = _item(inputs, outputs, reference_outputs)
        return {"key": "recall", "score": r.esperados_achados / r.denominador_recall if r.denominador_recall else 1.0}

    resultados = await aevaluate(alvo, data=nome, evaluators=[precisao, recall], client=client,
                                 experiment_prefix=f"analise {modelo}", max_concurrency=CONCORRENCIA,
                                 metadata={"modelo": modelo})
    saida: list[ResultadoItem] = []
    async for linha in resultados:
        exemplo, run = linha["example"], linha["run"]
        saida.append(_item(exemplo.inputs, run.outputs or {}, exemplo.outputs or {}))
    print(f"Experimento no LangSmith: {getattr(resultados, 'experiment_name', nome)} (dataset {nome!r})")
    return saida


async def main(todas: bool, usar_langsmith: bool) -> int:
    from app import db
    from app.budget.pricing import Pricing
    from app.config import get_settings
    from app.interview.prompts import Prompts
    from app.llm import LLM
    from app.usage import UsageRecorder

    s = get_settings()
    sm = db.init_engine(s.database_url)
    await db.create_schema(s.database_url)
    try:
        llm = LLM(s, Pricing.load(s.config_dir / "precos.yaml"), UsageRecorder(sm, s))
        prompts = Prompts(s.prompts_dir)
        itens = await _itens(sm, todas)
        if not itens:
            print("Nenhuma resposta revisada no golden set. Revise na tela (Golden set) ou rode com --todas.")
            return 1
        resultados: list[ResultadoItem] | None = None
        if usar_langsmith:
            if not os.environ.get("LANGSMITH_API_KEY"):
                print("LANGSMITH_API_KEY não está no .env: rodando só local.")
            else:
                try:
                    resultados = await _langsmith(llm, prompts, itens, s.model_rapido)
                except Exception as e:  # noqa: BLE001 - o eval local ainda vale
                    log.exception("Falha no LangSmith")
                    print(f"LangSmith falhou ({type(e).__name__}: {e}); rodando só local.")
        if resultados is None:
            resultados = await _local(llm, prompts, itens)
        rel = _relatorio(resultados, checar_sessoes(await _falas_da_persona(sm)), s.model_rapido)
    finally:
        await db.dispose()
    _imprimir(rel)
    pasta = s.data_dir / "evals"
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / f"analise-{datetime.now():%Y%m%d-%H%M%S}.json"
    arquivo.write_text(json.dumps(rel, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Resultado completo: {Path('data') / 'evals' / arquivo.name}")
    return 0 if rel["passou"] else 2


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--todas", action="store_true", help="inclui as respostas ainda não revisadas")
    ap.add_argument("--langsmith", action="store_true", help="registra o experimento no LangSmith")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)
    raise SystemExit(asyncio.run(main(args.todas, args.langsmith)))
