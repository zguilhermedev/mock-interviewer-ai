// Navegação por hash (#/revisao): o FastAPI serve um index.html só.
export function ir(caminho: string): void {
  window.location.hash = caminho;
}
