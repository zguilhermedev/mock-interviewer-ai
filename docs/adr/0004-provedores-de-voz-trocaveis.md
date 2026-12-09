# 0004 · Provedores de voz trocáveis, com nuvem e RX 580

**Status:** aceita · 2026-12-09

## Contexto
O PC tem uma RX 580 (AMD, sem CUDA). A voz não pode depender só dela, e o custo total tem teto de US$ 10 por mês.

## Decisão
Interfaces `SpeechToText` e `TextToSpeech` com adaptadores:
- STT: Deepgram Nova-3 (padrão na nuvem, com `filler_words=true` para manter "uh" e "um"), Groq Whisper (reserva barata) e whisper.cpp com Vulkan na RX 580, rodando nativo no Windows.
- TTS: Kokoro nos dois modos, local (Kokoro-FastAPI) e na nuvem (DeepInfra), pelo mesmo endpoint compatível com a OpenAI.

A ordem vem do `.env`; se um provedor falha, o próximo assume (`FallbackSTT`, `FallbackTTS`). No aviso de orçamento, o local passa à frente.

## Consequências
- A sessão continua com a RX 580 desligada.
- As personas mantêm as vozes do Kokoro nos dois modos (a lista de vozes da DeepInfra se confirma no primeiro teste).
- Fillers só são confiáveis com o Deepgram; com Whisper, as métricas de hesitação valem menos.
- Rejeitado: Deepgram Aura-2 como TTS (US$ 30 por milhão de caracteres, contra US$ 0,99 do Kokoro na DeepInfra).
