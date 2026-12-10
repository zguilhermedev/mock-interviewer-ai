# Mock Interviewer AI

App local para treinar entrevistas de emprego em inglês. A Emma (RH) e o David (técnica e final) conduzem a entrevista, um trilho paralelo analisa o inglês de cada resposta, e no fim sai um relatório com a avaliação da entrevista e do inglês. Os erros viram cartões de revisão espaçada.

**Status:** fase 1 concluída (entrevista por voz, relatório com fluência, erros consolidados e revisão diária); fase 2 em andamento: migrações, golden set e evals prontos, RAG a seguir. Ver [docs/fases.md](docs/fases.md) e [docs/evals.md](docs/evals.md).

## Como rodar

Precisa de Docker Desktop e de uma chave da [OpenAI](https://platform.openai.com/api-keys) (ou da Anthropic, ver docs/configuracao.md). Para a sua fala virar texto, uma chave da [Deepgram](https://console.deepgram.com). A voz da persona sai do Kokoro, que sobe junto no Docker, sem chave (docs/configuracao.md).

1. Copie `.env.example` para `.env` e cole as chaves.
2. Suba o app (banco, API e Kokoro):
   ```bash
   docker compose up --build
   ```
3. Importe o perfil e os flashcards do `bot-interviewer` (pasta `../../bot-interviewer`, ajustável no `.env`):
   ```bash
   docker compose run --rm api python -m app.importer.run
   ```
4. Abra http://localhost:8010 no Chrome ou no Edge, escolha a etapa e comece. Segure a barra de espaço enquanto responde e solte para enviar (ou digite). A documentação da API fica em http://localhost:8010/docs; a página simples da fase 0 continua em http://localhost:8010/teste.

Para validar tudo de uma vez (build, saúde da API, tela, importação, testes, voz e, com `-E2E`, entrevistas curtas por REST e por WebSocket), rode `powershell -ExecutionPolicy Bypass -File scripts\validar.ps1`. O resultado fica em `data\validacao.log`.

Para testar as chaves de voz (Deepgram, DeepInfra, Kokoro local, whisper-server):

```bash
docker compose run --rm api python -m app.voice.check
```

## Como funciona

```mermaid
flowchart LR
  UI[Navegador: React] -->|WebSocket: áudio e eventos| API[FastAPI]
  UI -->|REST: relatório, revisão| API
  API --> V[STT e TTS: Deepgram, DeepInfra ou local]
  API --> G[LangGraph: grafo da entrevista]
  G -->|persona em streaming, plano, avaliação| C[LLM: OpenAI ou Claude]
  API -->|análise de cada resposta, erros, correção da revisão| C
  API --> DB[(Postgres + pgvector)]
  G -->|checkpoints| DB
```

- **Grafo da entrevista** (`backend/app/interview/graph.py`): planejar → perguntar → aguardar a resposta (interrupt) → decidir entre follow-up, próximo tema ou encerrar → avaliar.
- **Trilho de análise** (`backend/app/interview/analysis.py`): cada resposta é analisada em paralelo pelo modelo rápido, sem atrasar a persona.
- **Orçamento** (`backend/app/budget/`): cada chamada grava o custo; em 80% do teto o app economiza, em 100% bloqueia novas sessões. Ver [docs/custos.md](docs/custos.md).
- **Voz** (`backend/app/voice/`): STT e TTS atrás de interfaces, com troca automática entre nuvem e RX 580. A sessão por voz (`routers/ws.py`) transcreve a resposta, mede a fluência e sintetiza a fala da persona frase a frase enquanto o LLM ainda escreve.
- **Aprendizado** (`backend/app/learning/`): no fim da sessão, os erros das análises viram regras, ocorrências e cartões de revisão espaçada (até 8 por sessão). A revisão corrige com o modelo rápido ou pela sua própria nota, sem custo.
- **Prompts** (`prompts/`): personas, plano, decisão, análise, avaliação e rubricas, versionados como arquivos.

Arquitetura completa em [docs/arquitetura.md](docs/arquitetura.md); decisões em [docs/adr/](docs/adr/).

## Estrutura

```
backend/
  app/
    budget/       preços e teto mensal
    interview/    grafo, análise, avaliação, serviço
    learning/     erros por regra, cartões e revisão
    golden/       importação do golden set
    evals/        precisão e recall da análise, regras da persona
    voice/        STT e TTS (Deepgram, Groq, whisper.cpp, Kokoro), fala em streaming
    importer/     importação do bot-interviewer
    routers/      rotas REST e o WebSocket da entrevista
    static/       página de teste da fase 0 (/teste)
  migrations/     migrações do banco (Alembic)
  tests/          testes unitários
frontend/         tela em React (início, sessão, relatório, revisão, histórico, golden set), build com esbuild
evals/            golden set sintético
prompts/          prompts e rubricas
config/           preços e termos técnicos da transcrição
docs/             arquitetura, configuração, custos, ADRs, fases
```

## Testes

```bash
cd backend
uv sync --group dev
uv run pytest -q
```

Os testes unitários cobrem repetição espaçada, preços e orçamento, cadeia de provedores de voz, métricas de fluência, leitura das respostas dos provedores, o importador, a fala em streaming (ordem do áudio, queda do TTS), latências e a consolidação dos erros em cartões. O CI roda lint, testes e compilação a cada push.

A tela compila com `cd frontend && npm install && npm run build` (o Docker faz isso no build da imagem).
