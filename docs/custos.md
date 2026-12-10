# Custos

Teto: **US$ 10 por mês**, somando LLM e voz na nuvem. Com os modelos da OpenAI e toda a voz na nuvem, o uso previsto fica perto de US$ 8; enquanto durar o crédito da Deepgram, ou com a voz local, perto de US$ 6.

## Preços (9 de dezembro de 2026)

Estão em `config/precos.yaml`, que é o que o app usa para calcular o custo de cada chamada.

| Item | Preço | Fonte |
| --- | --- | --- |
| GPT-6.1 Sol (plano e avaliação) | US$ 2 entrada, US$ 10 saída, US$ 0,10 cache, por milhão de tokens | [OpenAI](https://developers.openai.com/api/docs/pricing) |
| GPT-6.1 Terra (persona) | US$ 1 entrada, US$ 5 saída, US$ 0,05 cache | [OpenAI](https://developers.openai.com/api/docs/pricing) |
| GPT-6 Luna (análise e decisões) | US$ 0,10 entrada, US$ 0,50 saída, US$ 0,01 cache | [OpenAI](https://developers.openai.com/api/docs/pricing) |
| Claude Sonnet 5.5 (opcional) | US$ 2 entrada, US$ 10 saída, US$ 0,10 cache | [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) |
| Claude Haiku 5.5 (opcional) | US$ 0,10 entrada, US$ 0,50 saída | [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) |
| Deepgram Nova-3 | US$ 0,0048 por minuto (promoção; o normal é 0,0077) | [Deepgram](https://deepgram.com/pricing) |
| Groq Whisper Large v3 Turbo | US$ 0,04 por hora, mínimo de 10 s por pedido | [Groq](https://console.groq.com/docs/model/whisper-large-v3-turbo) |
| Kokoro na DeepInfra | US$ 0,99 por milhão de caracteres | [DeepInfra](https://deepinfra.com/hexgrad/Kokoro-82M/api) |
| Voz local (whisper.cpp, Kokoro-FastAPI) | grátis | — |

Os modelos de raciocínio da OpenAI cobram o raciocínio como tokens de saída. Por isso a persona e as decisões rodam com `reasoning_effort` "none" e a avaliação com "medium" (`backend/app/providers.py`).

## Estimativa mensal

22 entrevistas de 30 minutos, 10 práticas de 15 minutos e 30 revisões, com a voz na nuvem.

| Item | Custo (US$) |
| --- | --- |
| Entrevistas: persona (Terra), análise (Luna), plano e avaliação (Sol), cerca de US$ 0,22 cada | 4,80 |
| Práticas e revisão diária | 1,00 |
| STT (Deepgram, 430 minutos de fala) | 2,10 |
| TTS (Kokoro na DeepInfra, 160 mil caracteres) | 0,20 |
| **Total** | **8,10** |

Para ganhar folga: `MODEL_AVALIACAO=gpt-6.1-terra` corta o custo da avaliação pela metade, e o crédito de US$ 200 da Deepgram cobre o STT por muito tempo nesse volume. Os testes `test_estimativa_mensal_*` refazem estas contas com a tabela de preços.

## Controle de orçamento

- Cada chamada (LLM, STT, TTS) grava uma linha na tabela `uso`, com tokens, segundos ou caracteres e o custo em US$.
- O gasto do mês é a soma desde o dia 1, no fuso do `.env`. Aparece no topo da página e em `GET /api/uso/mes`.
- **80% do teto (US$ 8):** a persona passa para o modelo rápido e a voz local passa à frente da nuvem.
- **100% do teto:** novas sessões são recusadas (HTTP 402). A sessão em andamento encerra no próximo turno e termina com a avaliação.
- **Segunda trava:** o limite mensal no console de cada provedor (em platform.openai.com: Settings → Limits).

## Atualizar preços

Edite `config/precos.yaml` e reinicie a API (`docker compose restart api`). Um modelo novo no `.env` sem preço na tabela gera erro no log e custo zero, então cadastre o preço antes de trocar de modelo.

## Fase 1: o que a revisão e os erros custam

- Agrupar os erros de uma sessão por regra: uma chamada ao modelo rápido, menos de US$ 0,001.
- Corrigir um cartão de revisão com a IA: menos de US$ 0,0005. Dar a nota você mesmo não custa nada.
- Frase nova para cartões da caixa 3 em diante: uma chamada curta ao modelo rápido.

Uma revisão diária de 12 cartões corrigidos pela IA fica abaixo de US$ 0,20 por mês.

## Voz da persona local

Com o Kokoro do compose (padrão desde 10 dez), o TTS não custa nada: a estimativa mensal cai uns US$ 0,20 (a linha de TTS da tabela acima) em relação à voz toda na nuvem. A DeepInfra só entra se o Kokoro falhar e houver saldo na conta.

## Fase 2: termos técnicos e evals

- Termos técnicos na Deepgram (keyterm): +US$ 0,0013 por minuto de áudio, uns US$ 0,10 por mês no uso previsto. Sai do crédito inicial da Deepgram.
- Uma rodada de evals (36 respostas, modelo rápido): cerca de US$ 0,01.
