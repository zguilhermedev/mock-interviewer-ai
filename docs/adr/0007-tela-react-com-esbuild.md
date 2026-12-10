# 0007 · Tela em React com build pelo esbuild, sem Vite

**Status:** aceita · 2026-12-09

## Contexto
A página de teste da fase 0 ficou confusa. A fase 1 precisa de uma tela de verdade: sessão por voz com push-to-talk, relatório, revisão e histórico. O plano original citava React com Vite. O projeto é desenvolvido pelo Claude num ambiente sem acesso ao registro do npm, e o autor só roda o resultado.

## Decisão
React 19 + TypeScript, empacotado pelo esbuild num bundle só (`frontend/build.mjs`), sem servidor de desenvolvimento. O build roda num estágio Node do Dockerfile e o FastAPI serve `frontend/dist` em `/`. Rotas por hash, para não precisar de fallback no servidor. Dependências de execução: react, react-dom, marked e esbuild.

## Consequências
- O build que roda no Docker é o mesmo que o Claude roda e testa (com Playwright e um WebSocket falso) antes de entregar.
- Menos dependências e um build de menos de 1 s.
- Sem recarregamento automático durante o desenvolvimento; se a tela crescer muito, trocar para Vite é mudar o script de build, o código não muda.
- A checagem de tipos (`npm run typecheck`) roda no CI, fora do build da imagem.
