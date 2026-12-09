# 0001 · App web local-first em Python com FastAPI

**Status:** aceita · 2026-12-09

## Contexto
O tutor precisa de microfone, reprodução de áudio e uma interface de sessão. O autor é dev Java e está mirando vagas de AI Engineer com Python. O app roda no PC dele e, na fase 3, como demo pública.

## Decisão
App web: navegador + backend Python (FastAPI) em Docker Compose. Desktop, se fizer falta, depois, empacotando a mesma interface (Tauri).

## Consequências
- O navegador já resolve microfone e áudio; um código só serve local e na demo.
- LangGraph, LangSmith e as bibliotecas de voz são Python, e o projeto mostra Python no portfólio.
- Rejeitado: Java + Spring AI (o currículo já comprova Java) e desktop nativo na v1 (empacotamento sem ganho agora).
