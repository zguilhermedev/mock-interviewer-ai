# 0005 · Controle de orçamento no próprio app

**Status:** aceita · 2026-12-09

## Contexto
Teto de US$ 10 por mês, somando LLM e voz. Os limites dos consoles dos provedores são por provedor e não somam entre eles.

## Decisão
Cada chamada grava o custo na tabela `uso`, calculado por `config/precos.yaml`. Regras em `budget/guard.py`:
- abaixo de 80%: normal;
- de 80% a 100%: persona no modelo rápido e voz local primeiro;
- a partir de 100%: novas sessões recusadas; a sessão em andamento encerra no próximo turno, com avaliação.

## Consequências
- O gasto do mês aparece na interface e em `GET /api/uso/mes`.
- Modelo sem preço na tabela gera erro no log e custo zero: o preço precisa ser cadastrado antes de trocar de modelo.
- O limite de cada console continua como segunda trava.
