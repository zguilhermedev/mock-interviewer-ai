# Arquitetura

O documento completo, com diagramas, decisões, custos e roadmap, está no Claude Docs:
[Tutor de inglês para entrevistas — arquitetura](https://claude.ai/artifact/83vx3YDqpwDWxm2fwPA3M9). Este arquivo resume o que está implementado.

## Visão geral

App web local-first. O navegador fala só com a API (FastAPI): WebSocket na entrevista por voz, REST no resto. A API conduz a entrevista com LangGraph, chama o LLM (OpenAI por padrão, Claude opcional), usa STT na nuvem (ou whisper local) e TTS no Kokoro, que sobe junto no Docker, e guarda tudo no Postgres.

| Componente | Código | Estado |
| --- | --- | --- |
| API REST | `backend/app/main.py`, `routers/` | fase 0 |
| Grafo da entrevista | `interview/graph.py` | fase 0; follow-up que muda o ângulo na fase 1 |
| Trilho de análise | `interview/analysis.py` | fase 0 |
| Avaliação final | nó `avaliar` + `prompts/avaliacao.md` | fase 0; fluência medida no áudio na fase 1 |
| LLM com custo e teto | `llm.py`, `usage.py`, `budget/` | fase 0 |
| Adaptadores de voz | `voice/` | fase 0 |
| Sessão por voz (WebSocket, streaming, latência) | `routers/ws.py`, `voice/pipeline.py`, `voice/streaming.py` | fase 1 |
| Erros por regra, cartões e revisão | `learning/`, `routers/review.py` | fase 1 |
| Tela (React) | `frontend/` | fase 1 |
| Importação das skills | `importer/` | fase 0 |
| Migrações (Alembic) | `migrations/`, `app/migrations.py` | fase 2 |
| Golden set e evals | `golden/`, `evals/`, `routers/golden.py` | fase 2 |
| RAG, painel de progresso | — | fase 2 |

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

## Sessão por voz

Push-to-talk: o navegador grava enquanto a barra de espaço (ou o botão) fica pressionada e manda o áudio inteiro ao soltar. Um turno:

```mermaid
sequenceDiagram
  participant N as Navegador
  participant A as API (WebSocket)
  participant S as STT
  participant G as Grafo + LLM
  participant T as TTS
  N->>A: audio (webm/opus, base64)
  A->>S: transcrever
  S-->>A: texto + palavras com tempo
  A-->>N: transcricao (texto, ritmo, pausas, hesitações)
  A->>G: resposta do candidato (Command resume)
  loop tokens da persona
    G-->>A: token
    A-->>N: token (texto ao vivo)
    A->>T: frase completa
    T-->>A: mp3
    A-->>N: audio (seq 1, 2, 3...)
  end
  A-->>N: fala, latencia, sua_vez
```

- O texto da persona sai do `graph.astream(stream_mode="messages")`, filtrado pelos nós `perguntar` e `encerrar_entrevista`. Cada trecho fechado vai para o TTS na hora e o áudio sai na ordem. O primeiro trecho fecha já na primeira vírgula depois de 3 palavras, e nenhum passa de 140 caracteres (corta na última pausa antes disso), para a primeira voz sair cedo e a seguinte ficar pronta enquanto a anterior toca. Com o Kokoro local (CPU), as sínteses vão uma por vez e em WAV; com a DeepInfra, em paralelo e em MP3.
- Responder corta a fala da persona (o resto das frases daquele turno é descartado no navegador).
- Sem STT, a resposta vai por texto; sem TTS, a fala segue só em texto, com um aviso. A entrevista nunca para por causa da voz.
- A decisão entre follow-up e próximo tema vê a conversa inteira do tema e devolve um ângulo novo; a persona recebe as perguntas já feitas no tema, para não repetir.
- A transcrição recebe termos técnicos (`config/termos_tecnicos.txt` e `STT_TERMOS_EXTRAS`) como keyterm da Deepgram.
- Cada turno grava a latência (STT, primeiro token, primeiro áudio, total) em `latencia_turno`. Meta: persona falando até 3,5 s depois de soltar a tecla. O relatório mostra a mediana e a fração dentro da meta.
- Fechar a aba no meio não perde a sessão: ela fica "aberta" e pode ser retomada (`retomar`), encerrada com avaliação ou só encerrada, pelo relatório.
- Três saídas na tela da sessão: encerrar e avaliar; só encerrar (status `cancelada`, sem chamada ao LLM, também por `POST /api/sessoes/{id}/cancelar`, que funciona mesmo com a persona no meio de uma fala); recomeçar do zero (cancela e abre outra sessão com as mesmas opções). A voz da persona liga e desliga a qualquer momento.
- `GET /api/voz/teste` testa cada provedor de verdade (uma frase curta no TTS; a chave do STT numa rota gratuita; o servidor local no ar) e explica a falha ("DeepInfra: sem saldo na conta"). A tela inicial usa o resultado para avisar antes de começar e desmarcar a voz da persona quando não há TTS.

Protocolo (JSON, campo `tipo`):

| Navegador → API | Campos |
| --- | --- |
| `iniciar` | `etapa` (rh, tecnica, final), `max_temas`, `voz` (persona fala ou não) |
| `retomar` | `sessao_id`, `voz` |
| `audio` | `mime`, `dados` (base64, até 10 MB) |
| `texto` | `texto` |
| `encerrar` | — (encerra e gera a avaliação) |
| `cancelar` | — (só encerra: sem avaliação, sem cartões, sem custo) |
| `voz` | `ligada` (liga ou desliga a voz da persona nesta conexão) |

| API → navegador | Campos |
| --- | --- |
| `sessao` | `sessao_id`, `persona`, `etapa` |
| `historico` | `mensagens` (só no `retomar`) |
| `status` | `estado`: pensando ou transcrevendo |
| `transcricao` | `texto`, `metricas` (duração, palavras por minuto, pausas longas, hesitações por minuto, provedor, tempo do STT) |
| `token` | `texto` |
| `audio` | `seq`, `mime`, `dados` |
| `fala` | `texto` completo da persona |
| `latencia` | `stt_ms`, `primeiro_token_ms`, `primeiro_audio_ms`, `total_ms` |
| `sua_vez` | — |
| `avaliacao`, `fim` | `md` (relatório) |
| `cancelada` | `sessao_id` |
| `voz` | `ligada` |
| `aviso` | `codigo` (`tts` quando a voz caiu, com o motivo na mensagem), `mensagem` |
| `erro` | `mensagem`; depois vem `sua_vez` (dá para seguir) ou `sessao_falhou` |

## Aprendizado e revisão

Quando a sessão termina, `learning/service.py` roda em segundo plano:

1. Junta os erros das análises das respostas (sem repetir o mesmo trecho).
2. O modelo rápido agrupa os erros por regra, casando com as regras que já existem (`prompts/consolidar.md`). Se ele falhar, casa só texto idêntico.
3. Grava a regra (`erro`, com contagem e status ativo, dominado ou reincidente) e cada ocorrência.
4. Cria ou reativa até 8 cartões de inglês por sessão, reincidentes primeiro. Um erro que volta numa entrevista põe o cartão de volta na caixa 1.

A revisão (`learning/review.py`) usa as caixas de Leitner de `srs.py`. Da caixa 3 em diante, o cartão de inglês pede uma frase nova com o mesmo tipo de erro (`prompts/variante.md`), para treinar a regra em vez de decorar a frase. A correção sai do modelo rápido (`prompts/revisao.md`: o que estava certo, o que faltou, o que estava errado) ou da sua própria nota, sem custo. Dá para discordar da nota da IA e desfazer.

## Tela

React 19 com um bundle só, gerado pelo esbuild (ADR 0007) e servido pelo FastAPI em `/`. Rotas por hash: `#/` início, `#/sessao`, `#/relatorio/:id`, `#/revisao`, `#/historico`.

## Banco

14 tabelas (`backend/app/models.py`): perfil, processo, documento, pergunta, sessao, turno, avaliacao, erro, ocorrencia, cartao, revisao, latencia_turno, golden_item, uso. O esquema muda só por migração do Alembic (`backend/migrations/`), aplicada na subida do app; bancos criados antes recebem o carimbo da revisão 0001. Para uma mudança nova: altere o modelo e rode `docker compose run --rm api alembic revision --autogenerate -m "o que mudou"`. Os checkpoints do LangGraph ficam em tabelas próprias, criadas pelo `AsyncPostgresSaver`. Os áudios das respostas ficam em `data/audio/sessao_N/`.
