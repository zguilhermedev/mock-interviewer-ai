"""Ponto de entrada da API: uvicorn app.main:app"""

from __future__ import annotations

import logging
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from app.config import get_settings
from app.container import build_container
from app.routers import sessions, system

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with AsyncExitStack() as stack:
        app.state.container = await build_container(get_settings(), stack)
        yield


app = FastAPI(title="Mock Interviewer AI", version="0.1.0", lifespan=lifespan)
app.include_router(sessions.router)
app.include_router(system.router)


@app.exception_handler(Exception)
async def erro_inesperado(request: Request, exc: Exception) -> JSONResponse:
    """Devolve a causa em texto (ex.: chave da Anthropic inválida) para a página mostrar, em vez de um 500 mudo."""
    logging.getLogger("app").exception("Erro em %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {exc}"})


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
