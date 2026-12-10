"""Ponto de entrada da API: uvicorn app.main:app"""

from __future__ import annotations

import logging
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import REPO_ROOT, get_settings
from app.container import build_container
from app.routers import golden, review, sessions, system, ws

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
STATIC = Path(__file__).parent / "static"
FRONTEND = REPO_ROOT / "frontend" / "dist"  # gerado pelo build do Docker (npm run build)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with AsyncExitStack() as stack:
        app.state.container = await build_container(get_settings(), stack)
        yield


app = FastAPI(title="Mock Interviewer AI", version="0.2.0", lifespan=lifespan)
app.include_router(sessions.router)
app.include_router(system.router)
app.include_router(review.router)
app.include_router(golden.router)
app.include_router(ws.router)
if (FRONTEND / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")


@app.exception_handler(Exception)
async def erro_inesperado(request: Request, exc: Exception) -> JSONResponse:
    """Devolve a causa em texto (ex.: chave da Anthropic inválida) para a página mostrar, em vez de um 500 mudo."""
    logging.getLogger("app").exception("Erro em %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {exc}"})


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    """O app React quando o build existe; senão, a página de teste da fase 0."""
    app_react = FRONTEND / "index.html"
    return FileResponse(app_react if app_react.is_file() else STATIC / "index.html")


@app.get("/teste", include_in_schema=False)
async def pagina_de_teste() -> FileResponse:
    """Página simples da fase 0 (entrevista por texto via REST), útil para isolar problemas do app React."""
    return FileResponse(STATIC / "index.html")
