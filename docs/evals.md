# Evals

Os evals medem se a análise de inglês acerta e se a persona segue as regras. Toda mudança de prompt ou de modelo passa por eles antes de entrar.

## Golden set

São 36 respostas com os erros de inglês que a análise deveria apontar:

- **6 respostas suas**, de sessões reais (3 faladas e 3 digitadas). Ficam só no seu PC: `data/golden/respostas_reais.json`.
- **30 sintéticas**, escritas pelo Claude com os erros típicos de brasileiros (present perfect com since/for, preposições fixas, make e do, artigos, falsos cognatos, perguntas sem auxiliar, plural de information e feedback) e **11 sem erro nenhum**, com armadilhas de inglês correto ("actually" e "eventually" bem usados, "had we known", "I'm used to reading"). Estão no git: `evals/golden_sintetico.json`.

As anotações são do Claude, um modelo de outra família que o da análise (GPT), para o golden set não repetir os vícios do que está sendo medido. Você confere na tela **Golden set**: tira o que não é erro, adiciona o que faltou e marca **Confere**. Os evals usam só as respostas conferidas; enquanto nenhuma foi conferida, o `validar.ps1` usa todas.

O que conta como erro: gramática, vocabulário e uso. O que não conta: pontuação, maiúsculas, ortografia de resposta digitada, hesitações ("uh", "um") e palavras que são erro da transcrição ("Banco Winter" por "Banco Inter").

Para acrescentar respostas novas das suas sessões, peça ao Claude: ele lê as respostas, anota e gera um arquivo para importar.

## Como a correspondência funciona

Um erro apontado pela análise casa com um esperado quando os trechos se sobrepõem: pelo menos 60% das palavras de conteúdo do trecho menor estão no outro. Pronomes, artigos e preposições comuns não contam, para "I teach him" não casar com "I show him". Um erro apontado que cobre dois esperados vizinhos conta para os dois.

- **Precisão:** dos erros apontados, quantos são erros de verdade. Meta: **0,9**. Corrigir inglês certo é o pior erro de um tutor, por isso ela pesa mais.
- **Recall:** dos erros esperados, quantos foram apontados. Meta: **0,7**. A análise aponta no máximo 8 por resposta, então o denominador de cada resposta é limitado a 8.
- **Respostas sem erro com correção:** quantas das respostas certas receberam alguma correção. O ideal é zero.

O código está em `backend/app/evals/matching.py`, com testes.

## Regras da persona

Sem chamar o LLM, `backend/app/evals/persona.py` confere todas as falas gravadas do entrevistador: no máximo uma pergunta por fala, até 60 palavras (a abertura pode ir até 110) e só inglês.

## Como rodar

```
docker compose exec api python -m app.evals.run              # respostas conferidas
docker compose exec api python -m app.evals.run --todas      # inclui as pendentes
docker compose exec api python -m app.evals.run --langsmith  # também registra um experimento no LangSmith
```

Custa uns centavos: uma chamada do modelo rápido por resposta. O relatório sai no terminal (precisão, recall, falsos positivos, erros não achados, regras da persona) e completo em `data/evals/`. O `validar.ps1 -E2E` roda os evals no fim.

Com `--langsmith`, o golden set vira um dataset no LangSmith (o nome leva um hash do conteúdo: golden set igual, dataset igual) e cada rodada vira um experimento com precisão e recall por resposta, para comparar prompts e modelos lado a lado. Se o LangSmith falhar, o eval roda local e avisa.

## Primeiro resultado (10 dez)

Com as anotações do Claude ainda sem a sua revisão (36 respostas), a análise (gpt-6-luna) teve **precisão 0,95** e **recall 0,87**: 62 erros apontados, 3 falsos positivos, e 1 das 11 respostas corretas recebeu correção. A persona ficou 100% dentro das regras em 35 falas.

Dos 3 falsos positivos, um era falha da anotação ("in the last months" é mesmo pouco natural; entrou no golden set). Os outros dois ("pay the debt", "ask questions to the senior engineers") ficam para você decidir na revisão.

O experimento está no LangSmith, dataset "mock-interviewer golden set …", com precisão e recall por resposta.

## Ainda não feito

- **Consistência da rubrica:** a mesma transcrição avaliada 5 vezes, com variação máxima de 0,3 ponto. Custa umas 5 avaliações completas por rodada.
- **Fidelidade da transcrição:** em 10 respostas faladas, comparar a transcrição da Deepgram com o que você disse de fato. Precisa que você escreva o que disse.
