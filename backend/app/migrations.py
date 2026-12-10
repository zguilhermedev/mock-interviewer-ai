"""Aplica as migrações do Alembic na subida do app.

Bancos criados pelo create_all das fases 0 e 1 (com tabelas e sem a tabela alembic_version) recebem o carimbo da
revisão 0001, que descreve exatamente aquele esquema, e depois sobem para a última revisão.
"""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import create_engine, inspect, pool, text

log = logging.getLogger(__name__)
BACKEND = Path(__file__).resolve().parents[1]
BASELINE = "0001"


def config(url: str):  # noqa: ANN201 - alembic é importado aqui para não pesar nos testes
    from alembic.config import Config

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    cfg.attributes["url"] = url
    cfg.attributes["sem_log"] = True  # não troca a configuração de log do uvicorn
    return cfg


def aplicar(url: str) -> None:
    from alembic import command

    engine = create_engine(url, poolclass=pool.NullPool)
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            insp = inspect(conn)
            versionado, com_tabelas = insp.has_table("alembic_version"), insp.has_table("sessao")
    finally:
        engine.dispose()
    cfg = config(url)
    if com_tabelas and not versionado:
        log.info("Banco criado antes das migrações: carimbando a revisão %s", BASELINE)
        command.stamp(cfg, BASELINE)
    command.upgrade(cfg, "head")
