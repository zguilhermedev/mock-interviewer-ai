# Configuração

Tudo vem do `.env` (copie de `.env.example`). Comentários sempre em linha própria.

## Chaves de API

| Variável | Fase | Onde criar | Observação |
| --- | --- | --- | --- |
| `OPENAI_API_KEY` | 0 | platform.openai.com → API keys | LLM padrão. Defina também um limite mensal em Settings → Limits, como segunda trava. |
| `ANTHROPIC_API_KEY` | opcional | console.anthropic.com → API Keys | Só se trocar os modelos para `claude-*`. |
| `DEEPGRAM_API_KEY` | 1 | console.deepgram.com | Conta nova ganha US$ 200 de crédito que não expira. |
| `DEEPINFRA_API_KEY` | 1 | deepinfra.com → Dashboard → API Keys | Kokoro na nuvem, mesmo modelo do Kokoro local. |
| `GROQ_API_KEY` | 1, opcional | console.groq.com | Segunda opção de STT na nuvem, mais barata e com fala menos literal. |
| `LANGSMITH_API_KEY` | 0, opcional | smith.langchain.com → Settings → API Keys | Depois de colar, mude `LANGSMITH_TRACING=true`. |

## Voz

### Voz da persona: Kokoro local (padrão)

O `docker compose up` sobe o Kokoro-FastAPI junto com o app, na CPU, sem chave e sem custo. O primeiro `up` baixa a imagem (alguns GB) e o modelo leva alguns segundos para carregar; até lá, a persona fala só em texto. Ele fica em http://localhost:8880 também, para as skills. Se a porta estiver ocupada, troque `KOKORO_PORT` no `.env`.

A DeepInfra (abaixo) fica de reserva: com `DEEPINFRA_API_KEY` e saldo, entra quando o Kokoro falha, ou passa a ser a primeira com `TTS_PROVIDER=deepinfra`.

### Chaves de voz na nuvem

1. **Deepgram (STT):** crie a conta em console.deepgram.com, abra *API Keys* → *Create a New API Key*, dê um nome e copie a chave (ela só aparece uma vez). A conta nova vem com US$ 200 de crédito, que dá para anos de treino.
2. **DeepInfra (TTS):** crie a conta em deepinfra.com, abra *Dashboard* → *API Keys* e copie a chave. A DeepInfra é pré-paga: sem saldo, ela responde 402 e a persona fica sem voz. Adicione saldo em *Dashboard* → *Billing* (o mínimo basta por meses: o Kokoro custa US$ 0,99 por milhão de caracteres).
3. Cole no `.env`, cada uma na sua linha: `DEEPGRAM_API_KEY=...` e `DEEPINFRA_API_KEY=...`.
4. Reinicie o app (`docker compose up -d`) e teste: `docker compose exec api python -m app.voice.check`.

Alternativa para o STT: `GROQ_API_KEY` (console.groq.com) com `STT_PROVIDER=groq`. Sem nenhuma chave de voz, o app funciona por texto.

| Variável | Padrão | O que faz |
| --- | --- | --- |
| `STT_PROVIDER` | `deepgram` | Primeiro STT a tentar: `deepgram`, `groq` ou `local`. Os outros com credencial ficam de reserva. |
| `TTS_PROVIDER` | `local` | Primeiro TTS a tentar: `local` (Kokoro do compose) ou `deepinfra`. |
| `KOKORO_BASE_URL` | `http://kokoro:8880/v1` | Kokoro-FastAPI. Para um Kokoro fora do Docker: `http://host.docker.internal:8880/v1`. |
| `KOKORO_PORT` | `8880` | Porta do Kokoro no seu PC. |
| `WHISPER_SERVER_URL` | `http://host.docker.internal:8080` | whisper-server nativo no Windows. |
| `VOZ_EMMA`, `VOZ_DAVID`, `VOZ_SARAH` | `af_heart`, `am_michael`, `af_sarah` | Vozes do Kokoro por persona. |
| `VOZ_VELOCIDADE` | `0.9` | Um pouco mais lento que o normal, como nas skills. |
| `STT_TERMOS_TECNICOS` | `true` | Manda os termos de `config/termos_tecnicos.txt` para a Deepgram reconhecer melhor (keyterm, +US$ 0,0013 por minuto). |
| `STT_TERMOS_EXTRAS` | vazio | Nomes seus, separados por vírgula: empresas, projetos, produtos. Ficam fora do git. |
| `DEEPINFRA_TTS_BASE_URL` | `https://api.deepinfra.com/v1` | Endpoint compatível com o `/audio/speech` da OpenAI. Só mude se o teste de voz der 404. |
| `DEEPINFRA_TTS_MODEL` | `hexgrad/Kokoro-82M` | Modelo de TTS na DeepInfra. |

Se o provedor escolhido falhar, o app tenta o próximo. No aviso de orçamento (80%), o local passa à frente.

### Voz local na RX 580 (opcional)

**Kokoro:** já sobe com o app (serviço `kokoro`, imagem de CPU). A versão para GPU da imagem é só para NVIDIA; na RX 580, a CPU é o caminho.

**whisper-server:** roda fora do Docker, porque o Docker no Windows não dá acesso confiável à GPU AMD.

1. Compile o whisper.cpp com Vulkan (precisa do Vulkan SDK e do CMake):
   ```powershell
   git clone https://github.com/ggml-org/whisper.cpp
   cd whisper.cpp
   cmake -B build -DGGML_VULKAN=1 -DGGML_AVX512=OFF
   cmake --build build --config Release
   ```
2. Baixe um modelo em inglês: `models\download-ggml-model.cmd medium.en` (ou `small.en`, mais rápido).
3. Suba o servidor:
   ```powershell
   build\bin\Release\whisper-server.exe -m models\ggml-medium.en.bin --host 0.0.0.0 --port 8080
   ```
4. Teste com `docker compose run --rm api python -m app.voice.check`.

## Modelos e orçamento

| Variável | Padrão | O que faz |
| --- | --- | --- |
| `MODEL_PERSONA` | `gpt-6.1-terra` | Emma e David. No aviso de orçamento, passa para `MODEL_RAPIDO`. |
| `MODEL_AVALIACAO` | `gpt-6.1-sol` | Plano da entrevista e avaliação final. |
| `MODEL_RAPIDO` | `gpt-6-luna` | Análise de cada resposta, decisão de follow-up, agrupamento dos erros e correção da revisão. |
| `MONTHLY_BUDGET_USD` | `10` | Teto mensal, somando LLM e voz. |
| `BUDGET_WARN_FRACTION` | `0.8` | A partir desta fração do teto, o app economiza. |
| `TIMEZONE` | `America/Fortaleza` | Fuso usado para saber quando o mês vira. |

O provedor sai do nome do modelo: `claude-*` usa a Anthropic, o resto a OpenAI (ADR 0006). Para usar o Claude: `claude-sonnet-5-5`, `claude-sonnet-5-5` e `claude-haiku-5-5`. Todo modelo usado precisa ter preço em `config/precos.yaml`; sem preço, o custo não é contado e o log avisa.

## Porta

`API_PORT` (padrão `8010`) é a porta do app no seu PC. Se estiver ocupada, troque e rode `docker compose up -d` de novo.

## Importação

`BOT_INTERVIEWER_DIR` aponta para a pasta do bot-interviewer, relativa ao `docker-compose.yml` (padrão `../../bot-interviewer`). O importador lê `perfil/perfil.md`, os currículos, `processos/*/processo.md` e `flashcards/baralho.json`. Pode rodar de novo: atualiza em vez de duplicar.
