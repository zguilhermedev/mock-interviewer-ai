"""Monta as dependências do app uma vez, no início (lifespan)."""

from __future__ import annotations

from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import db
from app.budget.guard import BudgetLevel
from app.budget.pricing import Pricing
from app.config import Settings
from app.interview.analysis import AnalysisRunner
from app.interview.graph import GraphDeps, build_graph
from app.interview.prompts import Prompts
from app.interview.service import InterviewService
from app.llm import LLM
from app.usage import UsageRecorder


@dataclass
class Container:
    settings: Settings
    sm: async_sessionmaker[AsyncSession]
    pricing: Pricing
    prompts: Prompts
    usage: UsageRecorder
    llm: LLM
    interviews: InterviewService


async def _checkpointer(settings: Settings, stack: AsyncExitStack) -> Any:
    if settings.checkpointer == "memory":
        from langgraph.checkpoint.memory import InMemorySaver

        return InMemorySaver()
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    saver = await stack.enter_async_context(AsyncPostgresSaver.from_conn_string(settings.checkpointer_dsn))
    await saver.setup()
    return saver


async def build_container(settings: Settings, stack: AsyncExitStack) -> Container:
    sm = db.init_engine(settings.database_url)
    await db.create_schema()
    stack.push_async_callback(db.dispose)

    pricing = Pricing.load(settings.config_dir / "precos.yaml")
    prompts = Prompts(settings.prompts_dir)
    usage = UsageRecorder(sm, settings)
    llm = LLM(settings, pricing, usage)
    analysis = AnalysisRunner(llm, prompts, sm)

    async def bloqueado() -> bool:
        return (await usage.status()).level is BudgetLevel.BLOCKED

    graph = build_graph(GraphDeps(llm=llm, prompts=prompts, coletar_analises=analysis.collect,
                                  orcamento_bloqueado=bloqueado), await _checkpointer(settings, stack))
    interviews = InterviewService(graph, sm, usage, analysis, settings)
    return Container(settings=settings, sm=sm, pricing=pricing, prompts=prompts, usage=usage, llm=llm,
                     interviews=interviews)
