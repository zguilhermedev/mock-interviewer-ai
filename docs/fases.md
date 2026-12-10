# Fases

Cada fase termina quando você confirma o critério numa sessão de teste.

| Fase | Meta | Status | Entregas | Critério para seguir |
| --- | --- | --- | --- | --- |
| 0 · Fundação | 14 dez | concluída em 9 dez | Docker Compose, banco, grafo da entrevista por texto, análise e avaliação, controle de orçamento, interfaces de voz, importador | Uma entrevista por texto salva no banco, com avaliação |
| 1 · MVP de voz | 28 dez | código pronto em 9 dez; falta o seu teste com voz | Frontend React, push-to-talk, STT e TTS em streaming, relatório de inglês com registro de erros e fluência, revisão diária | 3 entrevistas reais no app, persona falando em até 3,5 s |
| 2 · Qualidade | 18 jan | — | RAG (currículo, JD, banco de perguntas), golden set e evals no LangSmith, painel de progresso, Alembic | Precisão de detecção de erros de 0,9 no golden set |
| 3 · Portfólio | 31 jan | — | Demo pública com perfil fictício, README final, guia de entrevista completo, extras (pronúncia, turnos automáticos) | Link e vídeo da demo no currículo |

## Resultado da fase 0 (9 dez)

- Build, banco e importação no Docker: 1 perfil, 2 currículos e 15 flashcards com 9 revisões.
- 41 testes unitários passando dentro do contêiner.
- Entrevista automática de RH (`validar.ps1 -E2E`) e entrevista manual na página de teste: transcrição, análise de cada resposta e avaliação salvas no banco. A automática custou US$ 0,07.

Levado para a fase 1:
- A página de teste é confusa; o frontend React a substitui.
- Quando a resposta não responde, o follow-up repete a pergunta quase igual. O follow-up deve mudar o ângulo (pedir um exemplo, perguntar o porquê).

## Fase 1: o que já está pronto (9 dez)

- Sessão por voz no WebSocket: push-to-talk, transcrição com métricas de fluência, texto da persona em streaming e voz frase a frase, latência gravada por turno, retomada de sessão aberta.
- Tela nova em React: início (etapa, temas, avisos de chave faltando, revisão do dia), sessão, relatório (veredito, fluência, latência, custo, correções por resposta), revisão e histórico. A página antiga continua em `/teste`.
- Erros agrupados por regra, ocorrências e até 8 cartões de inglês por sessão; revisão com frase nova da caixa 3 em diante, correção pela IA (certo, faltou, errado) ou pela sua nota.
- Avaliação com a subseção de fluência medida no áudio. Follow-up que muda o ângulo em vez de repetir a pergunta.
- Testado aqui: 56 testes unitários, lint e tipos no backend; a tela compilada e exercitada no Chromium com microfone falso e um servidor falso (iniciar, falar, digitar, encerrar, relatório, revisão, histórico).
- Não deu para testar aqui: o Docker, as chamadas reais à OpenAI, Deepgram e DeepInfra, e a latência de verdade. Isso é o seu teste de amanhã.

## Para amanhã (você)

1. **Chaves de voz.** Crie a chave da Deepgram (STT) e a da DeepInfra (TTS) e cole no `.env` (passo a passo em [configuracao.md](configuracao.md#chaves-de-voz-na-nuvem-o-caminho-mais-curto)). Sem elas, o app funciona, mas só por texto.
2. **Validar.** Na pasta do projeto: `powershell -ExecutionPolicy Bypass -File scripts\validar.ps1 -E2E`. O primeiro build demora mais (instala o Node para a tela). Custa uns US$ 0,20. Me avise quando terminar: eu leio o `data\validacao.log`.
3. **Três entrevistas por voz** em http://localhost:8010 (Chrome ou Edge; permita o microfone): uma de RH, uma técnica e uma final, com 3 ou 4 temas. Segure ESPAÇO enquanto responde e solte no fim. Repare no tempo que aparece embaixo ("Última resposta da persona em X s"; a meta é 3,5 s).
4. **Revisão.** Depois das entrevistas, abra *Revisão* e faça a fila do dia. Teste uma vez o "Discordo da nota".
5. **Me conte** em poucas linhas: a voz da persona ficou boa? A espera entre a sua resposta e a fala dela incomodou? O follow-up ainda repetiu pergunta? Algo na tela confundiu?
6. **Publicar:** `git push -u origin main`.

Se a voz falhar no passo 2, mande o log; dá para seguir por texto enquanto isso.

## Teste da fase 1

Critério: 3 entrevistas reais no app, com a persona começando a falar em até 3,5 s na mediana (o relatório de cada sessão mostra a mediana e a fração dos turnos dentro da meta).

## Teste da fase 0

1. Rode `powershell -ExecutionPolicy Bypass -File scripts\validar.ps1 -E2E` na pasta do projeto, ou siga o README até abrir http://localhost:8010.
2. Confira em http://localhost:8010/api/saude que `banco` está `ok` e `chaves_llm.openai` está `true`.
3. Faça uma entrevista de RH com 3 temas, respondendo em inglês. Teste também um follow-up: dê uma resposta vaga de propósito.
4. Encerre com o botão ou digitando "end interview" e leia a avaliação.
5. Confira em http://localhost:8010/api/sessoes/1 que a transcrição, as análises por resposta e a avaliação ficaram salvas.
6. Veja o custo da sessão no topo da página.

Se algo falhar, mande o log da API (`docker compose logs api`) na conversa.
