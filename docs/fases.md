# Fases

Cada fase termina quando você confirma o critério numa sessão de teste.

| Fase | Meta | Status | Entregas | Critério para seguir |
| --- | --- | --- | --- | --- |
| 0 · Fundação | 14 dez | concluída em 9 dez | Docker Compose, banco, grafo da entrevista por texto, análise e avaliação, controle de orçamento, interfaces de voz, importador | Uma entrevista por texto salva no banco, com avaliação |
| 1 · MVP de voz | 28 dez | próxima | Frontend React, push-to-talk, STT e TTS em streaming, relatório de inglês com registro de erros, revisão diária | 3 entrevistas reais no app, persona falando em até 3,5 s |
| 2 · Qualidade | 18 jan | — | RAG (currículo, JD, banco de perguntas), métricas de fluência no relatório, golden set e evals no LangSmith, painel de progresso, Alembic | Precisão de detecção de erros de 0,9 no golden set |
| 3 · Portfólio | 31 jan | — | Demo pública com perfil fictício, README final, guia de entrevista completo, extras (pronúncia, turnos automáticos) | Link e vídeo da demo no currículo |

## Resultado da fase 0 (9 dez)

- Build, banco e importação no Docker: 1 perfil, 2 currículos e 15 flashcards com 9 revisões.
- 41 testes unitários passando dentro do contêiner.
- Entrevista automática de RH (`validar.ps1 -E2E`) e entrevista manual na página de teste: transcrição, análise de cada resposta e avaliação salvas no banco. A automática custou US$ 0,07.

Levado para a fase 1:
- A página de teste é confusa; o frontend React a substitui.
- Quando a resposta não responde, o follow-up repete a pergunta quase igual. O follow-up deve mudar o ângulo (pedir um exemplo, perguntar o porquê).

## Teste da fase 0

1. Rode `powershell -ExecutionPolicy Bypass -File scripts\validar.ps1 -E2E` na pasta do projeto, ou siga o README até abrir http://localhost:8010.
2. Confira em http://localhost:8010/api/saude que `banco` está `ok` e `chaves_llm.openai` está `true`.
3. Faça uma entrevista de RH com 3 temas, respondendo em inglês. Teste também um follow-up: dê uma resposta vaga de propósito.
4. Encerre com o botão ou digitando "end interview" e leia a avaliação.
5. Confira em http://localhost:8010/api/sessoes/1 que a transcrição, as análises por resposta e a avaliação ficaram salvas.
6. Veja o custo da sessão no topo da página.

Se algo falhar, mande o log da API (`docker compose logs api`) na conversa.
