# 0006 · LLM com provedor escolhido pelo nome do modelo (OpenAI primeiro)

**Status:** aceita · 2026-12-09

## Contexto
O desenho original usava só a Claude API. O autor quer começar com uma chave da OpenAI e manter a opção de trocar depois.

## Decisão
O provedor sai do nome do modelo em `MODEL_PERSONA`, `MODEL_AVALIACAO` e `MODEL_RAPIDO`: `claude-*` usa a Anthropic (`ChatAnthropic`), o resto usa a OpenAI (`ChatOpenAI`). Padrões com OpenAI:
- persona: `gpt-6.1-terra`, raciocínio "none" (resposta rápida e natural);
- plano e avaliação: `gpt-6.1-sol`, raciocínio "low" e "medium";
- análise e decisões: `gpt-6-luna`, raciocínio "low" e "none".

## Consequências
- Trocar de provedor é mudar três variáveis no `.env`, desde que o modelo tenha preço em `config/precos.yaml`.
- Diferenças tratadas em `llm.py`: cache explícito só na Anthropic (a OpenAI faz cache do prefixo sozinha), sem `temperature` nos modelos de raciocínio da OpenAI e com folga de tokens de saída para o raciocínio.
- Os nomes e preços dos modelos da OpenAI mudam com frequência; um modelo inexistente aparece como erro 404 no primeiro teste.
