# Fases

Cada fase termina quando você confirma o critério numa sessão de teste.

| Fase | Meta | Entregas | Critério para seguir |
| --- | --- | --- | --- |
| 0 · Fundação | 14 dez | Docker Compose, banco, grafo da entrevista por texto, análise e avaliação, controle de orçamento, interfaces de voz, importador | Uma entrevista por texto salva no banco, com avaliação |
| 1 · MVP de voz | 28 dez | Frontend React, push-to-talk, STT e TTS em streaming, relatório de inglês com registro de erros, revisão diária | 3 entrevistas reais no app, persona falando em até 3,5 s |
| 2 · Qualidade | 18 jan | RAG (currículo, JD, banco de perguntas), métricas de fluência no relatório, golden set e evals no LangSmith, painel de progresso, Alembic | Precisão de detecção de erros de 0,9 no golden set |
| 3 · Portfólio | 31 jan | Demo pública com perfil fictício, README final, guia de entrevista completo, extras (pronúncia, turnos automáticos) | Link e vídeo da demo no currículo |

## Teste da fase 0

1. Rode `powershell -ExecutionPolicy Bypass -File scripts\validar.ps1 -E2E` na pasta do projeto, ou siga o README até abrir http://localhost:8010.
2. Confira em http://localhost:8010/api/saude que `banco` está `ok` e `chaves_llm.openai` está `true`.
3. Faça uma entrevista de RH com 3 temas, respondendo em inglês. Teste também um follow-up: dê uma resposta vaga de propósito.
4. Encerre com o botão ou digitando "end interview" e leia a avaliação.
5. Confira em http://localhost:8010/api/sessoes/1 que a transcrição, as análises por resposta e a avaliação ficaram salvas.
6. Veja o custo da sessão no topo da página.

Se algo falhar, mande o log da API (`docker compose logs api`) na conversa.
