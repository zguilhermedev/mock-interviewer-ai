"""Grafo da entrevista (LangGraph).

planejar -> perguntar -> aguardar (interrupt) -> decidir -+-> perguntar (follow-up ou próximo tema)
                                                         +-> encerrar_entrevista -> avaliar -> FIM

A persona só vê o histórico e o plano; a análise de cada resposta roda fora do grafo
(app/interview/analysis.py) e só entra na avaliação final.
"""

from __future__ import annotations

import json
import operator
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Any, TypedDict

import yaml
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.interview.prompts import Prompts
from app.interview.schemas import Decisao, Plano
from app.llm import LLM

MAX_FOLLOWUPS = 2
PERSONA_NODES = ("perguntar", "encerrar_entrevista")  # nós cujo texto vai para o candidato (streaming e TTS)
COMANDOS_FIM = {"end interview", "end the interview", "/end", "encerrar", "encerrar entrevista"}
DESCRICAO_ETAPA = {
    "rh": "HR screening interview (career story, motivation, behavioral questions in STAR format, practical topics)",
    "tecnica": "technical interview (deep dive into a real project, stack fundamentals, scenarios and trade-offs, "
               "a production incident)",
    "final": "final interview with the Engineering Manager (impact, ownership, decisions, conflict, leadership, "
             "career goals)",
}


class InterviewState(TypedDict, total=False):
    sessao_id: int
    etapa: str
    persona: str
    nome: str
    cargo_alvo: str
    nivel_alvo: str
    contexto: str
    max_temas: int
    plano: list[dict[str, str]]
    tema_idx: int
    followups: int
    proxima_acao: str  # abertura | followup | proximo | encerrar | encerrado
    encerrar: bool
    mensagens: Annotated[list[dict[str, str]], operator.add]
    avaliacao_md: str


@dataclass
class GraphDeps:
    llm: LLM
    prompts: Prompts
    coletar_analises: Callable[[int], Awaitable[list[dict[str, Any]]]]
    orcamento_bloqueado: Callable[[], Awaitable[bool]]


def is_end_command(texto: str) -> bool:
    return texto.strip().lower().strip(" .!") in COMANDOS_FIM


def to_history(mensagens: list[dict[str, str]], aviso_final: str | None = None) -> list[AnyMessage]:
    hist: list[AnyMessage] = [
        AIMessage(content=m["texto"]) if m["papel"] == "entrevistador" else HumanMessage(content=m["texto"])
        for m in mensagens
    ]
    if aviso_final and (not hist or isinstance(hist[-1], AIMessage)):
        hist.append(HumanMessage(content=aviso_final))
    return hist


def transcript(mensagens: list[dict[str, str]]) -> str:
    rotulo = {"entrevistador": "INTERVIEWER", "candidato": "CANDIDATE"}
    return "\n\n".join(f"{rotulo.get(m['papel'], m['papel'])}: {m['texto']}" for m in mensagens)


def _plano_texto(plano: list[dict[str, str]], idx: int) -> str:
    linhas = []
    for i, t in enumerate(plano):
        marca = "-> current" if i == idx else ("done" if i < idx else "next")
        linhas.append(f"{i + 1}. [{marca}] {t['tema']}: {t['pergunta']}")
    return "\n".join(linhas)


def build_graph(deps: GraphDeps, checkpointer: Any):
    def persona_system(state: InterviewState, diretriz: str) -> str:
        return deps.prompts.render(
            f"personas/{state['persona']}",
            nome=state.get("nome", "there"),
            etapa=DESCRICAO_ETAPA.get(state["etapa"], state["etapa"]),
            cargo_alvo=state.get("cargo_alvo", ""),
            nivel_alvo=state.get("nivel_alvo", ""),
            contexto=state.get("contexto", ""),
            plano=_plano_texto(state.get("plano", []), state.get("tema_idx", 0)),
            diretriz=diretriz,
        )

    async def planejar(state: InterviewState) -> dict:
        system = deps.prompts.render(
            "planejar", etapa=DESCRICAO_ETAPA.get(state["etapa"], state["etapa"]),
            cargo_alvo=state.get("cargo_alvo", ""), nivel_alvo=state.get("nivel_alvo", ""),
            contexto=state.get("contexto", ""), max_temas=state.get("max_temas", 5))
        plano = await deps.llm.structured(
            papel="planejar", system=system, history=[HumanMessage(content="Build the interview plan now.")],
            schema=Plano, sessao_id=state["sessao_id"])
        temas = [t.model_dump() for t in plano.temas][: state.get("max_temas", 5)]
        return {"plano": temas, "tema_idx": 0, "followups": 0, "proxima_acao": "abertura"}

    async def perguntar(state: InterviewState) -> dict:
        acao = state.get("proxima_acao", "abertura")
        tema = state["plano"][state["tema_idx"]]
        diretrizes = {
            "abertura": (f"Open the interview: greet {state.get('nome', 'the candidate')}, introduce yourself in one "
                         f"sentence, give a one-sentence agenda, then ask the first main question: "
                         f"\"{tema['pergunta']}\""),
            "followup": ("Ask exactly ONE follow-up question about the candidate's last answer. Do NOT repeat or "
                         "rephrase your previous question. Change the angle: ask for a specific example, the "
                         "candidate's own part, the reason behind a decision, the result, or what they would do "
                         "differently. If the last answer did not address your question, briefly and politely say so "
                         "and ask for one concrete example instead. Stay on the current topic."),
            "proximo": (f"Acknowledge briefly and neutrally, transition naturally, and ask the next main question: "
                        f"\"{tema['pergunta']}\""),
        }
        texto = await deps.llm.chat(
            papel="persona", system=persona_system(state, diretrizes.get(acao, diretrizes["proximo"])),
            history=to_history(state.get("mensagens", [])), sessao_id=state["sessao_id"], max_tokens=400)
        return {"mensagens": [{"papel": "entrevistador", "texto": texto}]}

    async def aguardar(state: InterviewState) -> dict:
        resposta = str(interrupt({"aguardando": "resposta"}))
        if is_end_command(resposta):
            return {"encerrar": True}
        return {"mensagens": [{"papel": "candidato", "texto": resposta.strip()}]}

    async def decidir(state: InterviewState) -> dict:
        if state.get("encerrar") or await deps.orcamento_bloqueado():
            return {"proxima_acao": "encerrar"}
        idx, fups = state["tema_idx"], state.get("followups", 0)
        acao = "proximo"
        if fups < MAX_FOLLOWUPS:
            msgs = state["mensagens"]
            pergunta = next((m["texto"] for m in reversed(msgs) if m["papel"] == "entrevistador"), "")
            resposta = next((m["texto"] for m in reversed(msgs) if m["papel"] == "candidato"), "")
            system = deps.prompts.render("decidir", etapa=DESCRICAO_ETAPA.get(state["etapa"], state["etapa"]),
                                         nivel_alvo=state.get("nivel_alvo", ""),
                                         objetivo=state["plano"][idx].get("objetivo", ""))
            pedido = (f"Interviewer's last question:\n{pergunta}\n\nCandidate's answer:\n{resposta}\n\n"
                      f"Follow-ups already asked on this topic: {fups} (maximum {MAX_FOLLOWUPS}).")
            d = await deps.llm.structured(papel="decidir", system=system, history=[HumanMessage(content=pedido)],
                                          schema=Decisao, sessao_id=state["sessao_id"], max_tokens=300)
            acao = d.acao
        if acao == "followup":
            return {"proxima_acao": "followup", "followups": fups + 1}
        if idx + 1 >= len(state["plano"]):
            return {"proxima_acao": "encerrar"}
        return {"proxima_acao": "proximo", "tema_idx": idx + 1, "followups": 0}

    def rota(state: InterviewState) -> str:
        return "encerrar_entrevista" if state.get("proxima_acao") == "encerrar" else "perguntar"

    async def encerrar_entrevista(state: InterviewState) -> dict:
        diretriz = ("Close the interview politely, in character: thank the candidate by name and say the team will "
                    "be in touch about next steps. Do not ask any question.")
        texto = await deps.llm.chat(
            papel="persona", system=persona_system(state, diretriz),
            history=to_history(state.get("mensagens", []), "[The candidate asked to end the interview now.]"),
            sessao_id=state["sessao_id"], max_tokens=200, allow_when_blocked=True)
        return {"mensagens": [{"papel": "entrevistador", "texto": texto}], "proxima_acao": "encerrado"}

    async def avaliar(state: InterviewState) -> dict:
        analises = await deps.coletar_analises(state["sessao_id"])
        system = deps.prompts.render(
            "avaliacao", etapa=state["etapa"], cargo_alvo=state.get("cargo_alvo", ""),
            nivel_alvo=state.get("nivel_alvo", ""), contexto=state.get("contexto", ""),
            rubrica=yaml.safe_dump(deps.prompts.rubrica(state["etapa"]), allow_unicode=True, sort_keys=False),
            plano=json.dumps(state.get("plano", []), ensure_ascii=False, indent=1),
            data=date.today().isoformat())
        pedido = (f"TRANSCRIPT\n\n{transcript(state.get('mensagens', []))}\n\n"
                  f"PER-ANSWER ENGLISH ANALYSIS AND FLUENCY MEASURED FROM AUDIO (JSON; fluency is null for typed "
                  f"answers)\n\n{json.dumps(analises, ensure_ascii=False, indent=1)}")
        md = await deps.llm.chat(papel="avaliacao", system=system, history=[HumanMessage(content=pedido)],
                                 sessao_id=state["sessao_id"], max_tokens=4000, temperature=0.2,
                                 allow_when_blocked=True)
        return {"avaliacao_md": md}

    g = StateGraph(InterviewState)
    g.add_node("planejar", planejar)
    g.add_node("perguntar", perguntar)
    g.add_node("aguardar", aguardar)
    g.add_node("decidir", decidir)
    g.add_node("encerrar_entrevista", encerrar_entrevista)
    g.add_node("avaliar", avaliar)
    g.add_edge(START, "planejar")
    g.add_edge("planejar", "perguntar")
    g.add_edge("perguntar", "aguardar")
    g.add_edge("aguardar", "decidir")
    g.add_conditional_edges("decidir", rota, {"perguntar": "perguntar", "encerrar_entrevista": "encerrar_entrevista"})
    g.add_edge("encerrar_entrevista", "avaliar")
    g.add_edge("avaliar", END)
    return g.compile(checkpointer=checkpointer)
