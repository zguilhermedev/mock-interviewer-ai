# 0003 · Voz em cascata (STT → LLM → TTS) com push-to-talk

**Status:** aceita · 2026-12-09

## Contexto
O tutor avalia o inglês do candidato. Para isso precisa do texto literal da resposta e dos tempos das palavras (ritmo, pausas, hesitações). Em entrevistas, o candidato faz pausas longas para pensar.

## Decisão
Pipeline em cascata: STT da resposta inteira, LLM, TTS frase a frase. O turno do candidato termina quando ele solta a tecla (push-to-talk), não por detecção de silêncio.

## Consequências
- Transcrição e timestamps ficam disponíveis para a análise e as métricas de fluência.
- Provedores trocáveis em cada etapa (ver ADR 0004).
- Latência maior que a de um modelo de voz para voz; a meta é a persona começar a falar em até 3,5 s.
- Rejeitado: APIs de voz para voz em tempo real (escondem a transcrição literal, custam mais e prendem a um fornecedor) e detecção automática de fim de fala na v1 (cortaria respostas no meio de uma pausa; pode entrar na fase 3 com Smart Turn).
