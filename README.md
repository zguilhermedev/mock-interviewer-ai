# Mock Interviewer AI

App local para treinar entrevistas de emprego em inglês. A Emma (RH) e o David (técnica e final) conduzem a entrevista, um trilho paralelo analisa o inglês de cada resposta, e no fim sai um relatório com a avaliação da entrevista e do inglês. Os erros viram cartões de revisão espaçada.

**Status:** fase 0, entrevista por texto de ponta a ponta. A voz (push-to-talk, STT e TTS) entra na fase 1. Ver [docs/fases.md](docs/fases.md).

## Como rodar

Precisa de Docker Desktop e de uma chave da [OpenAI](https://platform.openai.com/api-keys) (ou da Anthropic, ver docs/configuracao.md).

1. Copie `.env.example` para `.env` e cole a `OPENAI_API_KEY`.
2. Suba o app:
   ```bash
   docker compose up --build
   ```
3. Importe o perfil e os flashcards do `bot-interviewer` (pasta `../../bot-interviewer`, ajustável no `.env`):
   ```bash
   docker compose run --rm api python -m app.importer.run
   ```
4. Abra http://localhost:8010, escolha a etapa e comece. A documentação da API fica em http://localhost:8010/docs.

Para validar tudo de uma vez (build, saúde da API, importação, testes e, com `-E2E`, uma entrevista curta), rode `powershell -ExecutionPolicy Bypass -File scripts\validar.ps1`. O resultado fica em `data\validacao.log`.

Para testar as chaves de voz (Deepgram, DeepInfra, Kokoro local, whisper-server):

```bash
docker compose run --rm api python -m app.voice.check
```

## Como funciona

```mermaid
flowchart LR
  UI[Navegador] -->|REST| API[FastAPI]
  API --> G[LangGraph: grafo da entrevista]
  G -->|persona, plano, avaliação| C[LLM: OpenAI ou Claude]
  API -->|análise de cada resposta| C
  API --> DB[(Postgres + pgvector)]
  G -->|checkpoints| DB
  API -.->|fase 1| V[STT e TTS: Deepgram, DeepInfra ou local]
```

- **Grafo da entrevista** (`backend/app/interview/graph.py`): planejar → perguntar → aguardar a resposta (interrupt) → decidir entre follow-up, próximo tema ou encerrar → avaliar.
- **Trilho de análise** (`backend/app/interview/analysis.py`): cada resposta é analisada em paralelo pelo modelo rápido, sem atrasar a persona.
- **Orçamento** (`backend/app/budget/`): cada chamada grava o custo; em 80% do teto o app economiza, em 100% bloqueia novas sessões. Ver [docs/custos.md](docs/custos.md).
- **Voz** (`backend/app/voice/`): STT e TTS atrás de interfaces, com troca automática entre nuvem e RX 580.
- **Prompts** (`prompts/`): personas, plano, decisão, análise, avaliação e rubricas, versionados como arquivos.

Arquitetura completa em [docs/arquitetura.md](docs/arquitetura.md); decisões em [docs/adr/](docs/adr/).

## Estrutura

```
backend/
  app/
    budget/       preços e teto mensal
    interview/    grafo, análise, avaliação, serviço
    voice/        STT e TTS (Deepgram, Groq, whisper.cpp, Kokoro)
    importer/     importação do bot-interviewer
    routers/      rotas da API
    static/       página de teste da fase 0
  tests/          testes unitários
prompts/          prompts e rubricas
config/           tabela de preços
docs/             arquitetura, configuração, custos, ADRs, fases
```

## Testes

```bash
cd backend
uv sync --group dev
uv run pytest -q
```

Os testes unitários cobrem repetição espaçada, preços e orçamento, cadeia de provedores de voz, métricas de fluência, leitura das respostas dos provedores e o importador. O CI roda lint, testes e compilação a cada push.
