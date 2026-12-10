"""Ambiente do Alembic. Roda síncrono (o psycopg 3 serve aos dois modos com a mesma URL).

Só as tabelas do app entram na comparação: as do checkpointer do LangGraph ficam de fora.
"""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app import models  # noqa: F401 - registra as tabelas no metadata
from app.db import Base

config = context.config
if config.config_file_name is not None and not config.attributes.get("sem_log"):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def incluir(name: str | None, type_: str, parent_names: dict) -> bool:
    """Compara só as tabelas que o app declara (o LangGraph cria e migra as dele)."""
    if type_ == "table":
        return name in target_metadata.tables
    return True


def _url() -> str:
    url = config.attributes.get("url") or os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("Defina DATABASE_URL para rodar as migrações.")
    return url


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True, include_name=incluir)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, include_name=incluir,
                          compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
