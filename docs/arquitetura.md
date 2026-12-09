# Arquitetura

O documento completo, com diagramas, decisões, custos e roadmap, está no Claude Docs:
[Tutor de inglês para entrevistas — arquitetura](https://claude.ai/artifact/83vx3YDqpwDWxm2fwPA3M9). Este arquivo resume o que está implementado.

## Visão geral

App web local-first. O navegador fala só com a API (FastAPI). A API conduz a entrevista com LangGraph, chama o LLM (OpenAI por padrão, Claude opcional), guarda tudo no Postgres e, a partir da fase 1, usa STT e TTS na nuvem ou na RX 580.

| Componente | Código | Estado |
| --- | --- | --- |
| API REST | `backend/app/main.py`, `routers/` | fase 0 |
| Grafo da entrevista | `interview/graph.py` | fase 0 |
| Trilho de análise | `interview/analysis.py` | fase 0 |
| Avaliação final | nó `avaliar` + `prompts/avaliacao.md` | fase 0 |
| LLM com custo e teto | `llm.py`, `usage.py`, `budget/` | fase 0 |
| Interfaces e adaptadores de voz | `voice/` | fase 0 (prontos, usados na fase 1) |
| Importação das skills | `importer/` | fase 0 |
| Repetição espaçada | `srs.py` | fase 0 (lógica), telas na fase 1 |
| Push-to-talk, WebSocket, frontend React | — | fase 1 |
| RAG, métricas de fluência no relatório, evals | — | fase 2 |

## Grafo da entrevista

```mermaid
flowchart LR
  S((início)) --> P[planejar]
  P --> Q[perguntar]
  Q --> W[aguardar: interrupt]
  W --> D{decidir}
  D -->|follow-up ou próximo tema| Q
  D -->|fim dos temas, end interview ou teto| E[encerrar_entrevista]
  E --> A[avaliar]
  A --> F((fim))
```

- **planejar** (modelo de avaliação): monta de 2 a 8 temas a partir do perfil, da etapa e da JD. O candidato não vê o plano.
- **perguntar** (modelo da persona): abertura, follow-up ou próximo tema, conforme a decisão anterior.
- **aguardar**: `interrupt()` do LangGraph. A sessão fica parada no checkpoint do Postgres até a resposta chegar.
- **decidir** (modelo rápido): follow-up (no máximo 2 por tema) ou próximo tema. Também encerra se o teto do mês foi atingido.
- **avaliar** (modelo de avaliação): rubrica da etapa + transcrição + análises do inglês → relatório em Markdown.

## Dois trilhos

A persona só recebe o histórico e o plano, para continuar neutra como numa entrevista real. A análise de cada resposta (erros, frases pouco naturais, lacunas de vocabulário, notas de conteúdo) roda em paralelo no modelo rápido e fica em `turno.analise`. A avaliação final espera as análises pendentes antes de escrever o relatório.

## Banco

12 tabelas (`backend/app/models.py`): perfil, processo, documento, pergunta, sessao, turno, avaliacao, erro, ocorrencia, cartao, revisao, uso. Na fase 0 o esquema é criado no início do app; na fase 2 passa para migrações com Alembic. Os checkpoints do LangGraph ficam em tabelas próprias, criadas pelo `AsyncPostgresSaver`.
