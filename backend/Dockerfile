# Contexto de build: raiz do repositório (ver docker-compose.yml)

# 1) Tela (React + esbuild) -> /frontend/dist
FROM node:22-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json ./
RUN npm install --omit=dev --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2) API (FastAPI), que também serve a tela
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# ffmpeg converte o áudio do navegador para o whisper-server local (fase 1)
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

WORKDIR /app/backend
COPY backend/pyproject.toml ./
RUN uv pip install --system --no-cache -r pyproject.toml

COPY backend/ ./
COPY prompts/ /app/prompts/
COPY config/ /app/config/
COPY evals/ /app/evals/
COPY --from=frontend /frontend/dist /app/frontend/dist

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
