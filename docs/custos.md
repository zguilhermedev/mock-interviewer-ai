# Custos

Teto: **US$ 10 por mês**, somando LLM e voz na nuvem. O uso previsto fica perto de US$ 7 com toda a voz na nuvem e perto de US$ 5 com a voz local.

## Preços (9 de dezembro de 2026)

Estão em `config/precos.yaml`, que é o que o app usa para calcular o custo de cada chamada.

| Item | Preço | Fonte |
| --- | --- | --- |
| Claude Sonnet 5.5 | US$ 2 entrada, US$ 10 saída, US$ 0,10 cache, por milhão de tokens | [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) |
| Claude Haiku 5.5 | US$ 0,10 entrada, US$ 0,50 saída, por milhão de tokens | [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) |
| Deepgram Nova-3 | US$ 0,0048 por minuto (promoção; o normal é 0,0077) | [Deepgram](https://deepgram.com/pricing) |
| Groq Whisper Large v3 Turbo | US$ 0,04 por hora, mínimo de 10 s por pedido | [Groq](https://console.groq.com/docs/model/whisper-large-v3-turbo) |
| Kokoro na DeepInfra | US$ 0,99 por milhão de caracteres | [DeepInfra](https://deepinfra.com/hexgrad/Kokoro-82M/api) |
| Voz local (whisper.cpp, Kokoro-FastAPI) | grátis | — |

## Estimativa mensal

22 entrevistas de 30 minutos, 10 práticas de 15 minutos e 30 revisões, com a voz na nuvem.

| Item | Custo (US$) |
| --- | --- |
| Entrevistas: persona, análise e avaliação | 4,00 |
| Práticas e revisão diária | 1,00 |
| STT (Deepgram, 430 minutos de fala) | 2,10 |
| TTS (Kokoro na DeepInfra, 160 mil caracteres) | 0,20 |
| **Total** | **7,30** |

O crédito de US$ 200 da Deepgram cobre o STT por muito tempo nesse volume. O teste `test_estimativa_mensal_do_doc_cabe_no_teto` refaz esta conta com a tabela de preços.

## Controle de orçamento

- Cada chamada (LLM, STT, TTS) grava uma linha na tabela `uso`, com tokens, segundos ou caracteres e o custo em US$.
- O gasto do mês é a soma desde o dia 1, no fuso do `.env`. Aparece no topo da página e em `GET /api/uso/mes`.
- **80% do teto (US$ 8):** a persona passa para o Haiku e a voz local passa à frente da nuvem.
- **100% do teto:** novas sessões são recusadas (HTTP 402). A sessão em andamento encerra no próximo turno e termina com a avaliação.
- **Segunda trava:** o limite mensal no console de cada provedor.

## Atualizar preços

Edite `config/precos.yaml` e reinicie a API (`docker compose restart api`). Um modelo novo no `.env` sem preço na tabela gera erro no log e custo zero, então cadastre o preço antes de trocar de modelo.
