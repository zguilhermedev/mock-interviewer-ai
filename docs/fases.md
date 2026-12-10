# Fases

Cada fase termina quando você confirma o critério numa sessão de teste.

| Fase | Meta | Status | Entregas | Critério para seguir |
| --- | --- | --- | --- | --- |
| 0 · Fundação | 14 dez | concluída em 9 dez | Docker Compose, banco, grafo da entrevista por texto, análise e avaliação, controle de orçamento, interfaces de voz, importador | Uma entrevista por texto salva no banco, com avaliação |
| 1 · MVP de voz | 28 dez | concluída em 10 dez | Frontend React, push-to-talk, STT e TTS em streaming, relatório de inglês com registro de erros e fluência, revisão diária | 3 entrevistas reais no app, persona falando em até 3,5 s |
| 2 · Qualidade | 18 jan | em andamento | RAG (currículo, JD, banco de perguntas), golden set e evals no LangSmith, painel de progresso, Alembic | Precisão de detecção de erros de 0,9 no golden set |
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

## O que a validação de 10 dez mostrou

- Build, tela, importação e testes: ok. A persona chega em streaming (116 pedaços de texto numa sessão de RH).
- Voz da persona: a DeepInfra respondeu 402 (conta sem saldo) e o Kokoro local estava desligado, então a persona ficou só em texto.
- Ajustes feitos depois: "Só encerrar" (sem avaliação e sem custo), "Recomeçar do zero", voz da persona que liga e desliga no meio da sessão, aviso com o motivo da falha e teste de voz na tela inicial.

## Fase 1 encerrada (10 dez)

As 3 entrevistas por voz foram feitas. Fica em aberto a latência: a primeira medição (sessão 8, Kokoro na CPU) deu 6,9 s de mediana até a persona começar a falar, com 0% dos turnos dentro de 3,5 s. Por etapa: transcrição 1,3 s; primeiro texto da persona 3,6 s; primeira voz 6,9 s. No Kokoro de CPU, uma frase de 108 caracteres leva 2,3 s em WAV e 2,8 s em MP3.

Ajustes feitos em seguida: o primeiro trecho falado fecha na primeira vírgula (depois de 3 palavras), trechos de até 140 caracteres, WAV no Kokoro local, uma síntese por vez na CPU e o tempo de cada chamada ao LLM gravado em `uso`. O relatório mostra onde vai o tempo. Próximas opções, se não bastar: tirar a chamada de decisão antes da persona, transcrição em streaming e uma confirmação curta pré-gravada ("I see.") logo depois da resposta.

## Fase 2: o que já está pronto (10 dez)

- **Migrações com Alembic.** A revisão 0001 descreve o esquema das fases 0 e 1; o seu banco recebe esse carimbo na primeira subida, sem perder nada, e depois sobe para a 0002 (tabela do golden set). O `validar.ps1` confere que um banco novo, migrado do zero, bate com os modelos.
- **Termos técnicos na transcrição.** A Deepgram recebe os termos de `config/termos_tecnicos.txt` (Kafka, Spring Boot, idempotency, LangGraph...) e os nomes do `STT_TERMOS_EXTRAS` do seu `.env` (Banco Inter, Akross...).
- **Follow-up sem repetir.** A decisão vê a conversa inteira do tema e nomeia um ângulo novo; a persona recebe a lista das perguntas já feitas no tema e não pode repeti-las. Se a resposta não atendeu a pergunta e já houve um follow-up, a entrevista segue para o próximo tema.
- **Golden set:** 36 respostas (6 suas, 30 sintéticas, 11 sem erro) anotadas pelo Claude, e a tela **Golden set** para você conferir.
- **Evals:** precisão e recall da análise contra o golden set, regras da persona nas falas gravadas, relatório em `data/evals/` e experimento no LangSmith. Detalhes em [evals.md](evals.md).

Validado em 10 dez: a migração carimbou o banco e subiu para a 0002, o banco novo do zero bate com os modelos, o golden set entrou (36 itens) e os evals deram precisão 0,95 e recall 0,87 antes da sua revisão (ver [evals.md](evals.md)).

## Próximos passos

1. **Você:** confira o golden set na tela (uns 20 minutos). É estudo também: cada item é uma correção explicada.
2. **Claude:** depois da sua revisão, rodar os evals de novo e, se cair abaixo da meta, ajustar o prompt da análise.
3. **Você:** escolher o provedor de embeddings entre as opções que o Claude levantar; depois, RAG com pgvector.

## Fase 2: ordem combinada em 10 dez

Medir antes de mexer: o critério da fase é a precisão na detecção de erros, e toda mudança de prompt precisa de uma base para comparar.

1. **Antes de começar (você):** a mediana da latência de uma sessão por voz; a chave do LangSmith no `.env` com `LANGSMITH_TRACING=true`; 2 ou 3 vagas reais (Java remoto e AI Engineer) para o RAG.
2. **Preparação (Claude):** migrações com Alembic; termos técnicos do currículo na transcrição (keyterm da Deepgram); follow-up que muda o ângulo quando a resposta foge da pergunta.
3. **Golden set e evals:** 30 respostas reais com os erros pré-anotados pelo Claude e revisados por você; evals no LangSmith (precisão e recall dos erros, consistência da rubrica, regras da persona, fidelidade da transcrição).
4. **RAG com pgvector** (o Postgres do projeto já é a imagem com pgvector): você escolhe o provedor de embeddings; currículo, histórias STAR, job descriptions e banco de perguntas.
5. **Depois:** cadastro de vagas pela tela, painel de progresso, prática fora da entrevista.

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
