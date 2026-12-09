# 0002 · LangGraph para conduzir a entrevista

**Status:** aceita · 2026-12-09

## Contexto
A entrevista tem estados (planejar, perguntar, esperar o candidato, decidir, encerrar, avaliar), precisa ficar parada por minutos esperando a resposta e retomar do mesmo ponto, inclusive depois de reiniciar a API.

## Decisão
Um `StateGraph` do LangGraph, com `interrupt()` no nó `aguardar` e `AsyncPostgresSaver` como checkpointer. Cada nó é uma função assíncrona com dependências injetadas (`GraphDeps`).

## Consequências
- Pausar e retomar vem pronto; o estado fica no mesmo Postgres do app.
- Cada nó aparece como um passo no trace do LangSmith.
- O banco do app e o checkpoint precisam ficar em sincronia: o serviço grava as falas novas a partir do estado do grafo (`InterviewService._sync`). Uma falha no meio do grafo marca a sessão com status `erro`.
- Rejeitado: loop escrito à mão (teria de reinventar persistência e retomada) e agente genérico (a ordem da entrevista é fixa, não precisa de um agente escolhendo ferramentas).
