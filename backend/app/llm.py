"""Chamadas ao LLM (OpenAI ou Anthropic) com registro de custo e respeito ao teto mensal.

Cada chamada informa o `papel` (persona, planejar, decidir, analise, avaliacao). O modelo sai do papel e da
situação do orçamento (no aviso, a persona passa para o modelo rápido). O provedor sai do nome do modelo:
"claude-*" vai para a Anthropic, o resto para a OpenAI.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Literal, TypeVar

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage
from pydantic import BaseModel

from app.budget.guard import BudgetLevel, persona_model
from app.budget.pricing import Pricing
from app.config import Settings
from app.providers import openai_effort, openai_max_tokens, provider_for
from app.usage import UsageRecorder

log = logging.getLogger(__name__)
Papel = Literal["persona", "planejar", "decidir", "analise", "avaliacao", "consolidar", "revisao"]
M = TypeVar("M", bound=BaseModel)


class BudgetExceededError(RuntimeError):
    pass


class MissingKeyError(RuntimeError):
    pass


def _usage(msg: AIMessage, provedor: str) -> tuple[int, int, int, int]:
    """(entrada fora do cache, saída, leitura de cache, escrita de cache)."""
    raw = (msg.response_metadata or {}).get("usage") or {}
    if provedor == "anthropic" and raw:
        return (int(raw.get("input_tokens") or 0), int(raw.get("output_tokens") or 0),
                int(raw.get("cache_read_input_tokens") or 0), int(raw.get("cache_creation_input_tokens") or 0))
    um = msg.usage_metadata or {}
    det = um.get("input_token_details") or {}
    lido, escrito = int(det.get("cache_read") or 0), int(det.get("cache_creation") or 0)
    return max(0, int(um.get("input_tokens") or 0) - lido - escrito), int(um.get("output_tokens") or 0), lido, escrito


def _text(msg: AIMessage) -> str:
    if isinstance(msg.content, str):
        return msg.content.strip()
    partes = [b.get("text", "") for b in msg.content if isinstance(b, dict) and b.get("type") == "text"]
    return "".join(partes).strip()


class LLM:
    def __init__(self, settings: Settings, pricing: Pricing, usage: UsageRecorder) -> None:
        self._s = settings
        self._pricing = pricing
        self._usage = usage

    async def _model_for(self, papel: Papel, allow_when_blocked: bool) -> str:
        status = await self._usage.status()
        if status.level is BudgetLevel.BLOCKED and not allow_when_blocked:
            raise BudgetExceededError(
                f"Teto mensal atingido (US$ {status.spent:.2f} de US$ {status.limit:.2f}).")
        if papel == "persona":
            return persona_model(status, self._s.model_persona, self._s.model_rapido)
        if papel in ("planejar", "avaliacao"):
            return self._s.model_avaliacao
        return self._s.model_rapido

    def _client(self, model: str, papel: Papel, max_tokens: int, temperature: float) -> Any:
        if provider_for(model) == "anthropic":
            if not self._s.anthropic_api_key:
                raise MissingKeyError(f"O modelo {model} é da Anthropic, mas ANTHROPIC_API_KEY está vazia no .env.")
            from langchain_anthropic import ChatAnthropic

            return ChatAnthropic(model=model, max_tokens=max_tokens, temperature=temperature,
                                 api_key=self._s.anthropic_api_key, max_retries=2)
        if not self._s.openai_api_key:
            raise MissingKeyError(f"O modelo {model} é da OpenAI, mas OPENAI_API_KEY está vazia no .env.")
        from langchain_openai import ChatOpenAI

        # Os modelos de raciocínio da OpenAI não aceitam temperature: fica o padrão do modelo.
        # stream_usage: com a persona em streaming, a OpenAI só manda os tokens gastos se pedirmos.
        kwargs: dict[str, Any] = {"model": model, "api_key": self._s.openai_api_key, "max_retries": 2,
                                  "max_tokens": openai_max_tokens(papel, max_tokens), "stream_usage": True}
        if esforco := openai_effort(papel):
            kwargs["reasoning_effort"] = esforco
        return ChatOpenAI(**kwargs)

    @staticmethod
    def _messages(system: str, history: list[AnyMessage], provedor: str) -> list[AnyMessage]:
        if provedor == "anthropic":
            # cache_control: o system prompt repetido a cada turno custa o preço de cache
            sistema = SystemMessage(content=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}])
        else:
            sistema = SystemMessage(content=system)  # a OpenAI faz cache do prefixo sozinha
        if not history or not isinstance(history[0], HumanMessage):
            history = [HumanMessage(content="[The session starts now.]"), *history]
        return [sistema, *history]

    async def _record(self, msg: AIMessage, model: str, papel: Papel, sessao_id: int | None, ms: int) -> None:
        provedor = provider_for(model)
        entrada, saida, lido, escrito = _usage(msg, provedor)
        try:
            custo = self._pricing.llm_cost(model, input_tokens=entrada, output_tokens=saida,
                                           cache_read_tokens=lido, cache_write_tokens=escrito)
        except KeyError:
            log.error("Modelo %s sem preço em precos.yaml; custo registrado como zero", model)
            custo = 0.0
        await self._usage.record(
            operacao="llm", provedor=provedor, modelo=model, papel=papel, quantidade=entrada + saida + lido + escrito,
            unidade="tokens", custo_usd=custo, sessao_id=sessao_id,
            detalhes={"input": entrada, "output": saida, "cache_read": lido, "cache_write": escrito, "ms": ms})

    async def chat(self, *, papel: Papel, system: str, history: list[AnyMessage], sessao_id: int | None = None,
                   max_tokens: int = 600, temperature: float = 0.7, allow_when_blocked: bool = False) -> str:
        model = await self._model_for(papel, allow_when_blocked)
        t0 = time.perf_counter()
        msg = await self._client(model, papel, max_tokens, temperature).ainvoke(
            self._messages(system, history, provider_for(model)),
            config={"tags": [papel], "metadata": {"sessao_id": sessao_id}})
        await self._record(msg, model, papel, sessao_id, int((time.perf_counter() - t0) * 1000))
        texto = _text(msg)
        if not texto:
            raise RuntimeError(f"O modelo {model} devolveu resposta vazia ({papel}); aumente max_tokens ou troque o modelo.")
        return texto

    async def structured(self, *, papel: Papel, system: str, history: list[AnyMessage], schema: type[M],
                         sessao_id: int | None = None, max_tokens: int = 1500, temperature: float = 0.2,
                         allow_when_blocked: bool = False) -> M:
        model = await self._model_for(papel, allow_when_blocked)
        runnable = self._client(model, papel, max_tokens, temperature).with_structured_output(schema, include_raw=True)
        t0 = time.perf_counter()
        out = await runnable.ainvoke(self._messages(system, history, provider_for(model)),
                                     config={"tags": [papel], "metadata": {"sessao_id": sessao_id}})
        raw = out.get("raw")
        if isinstance(raw, AIMessage):
            await self._record(raw, model, papel, sessao_id, int((time.perf_counter() - t0) * 1000))
        if out.get("parsing_error") or out.get("parsed") is None:
            raise ValueError(f"Saída estruturada inválida ({papel}, {model}): {out.get('parsing_error')}")
        return out["parsed"]
