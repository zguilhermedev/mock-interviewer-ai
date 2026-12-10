// Toca as frases da persona na ordem (seq), uma depois da outra. Interromper limpa a fila.

type Ouvinte = (tocando: boolean) => void;

function base64ParaUrl(base64: string, mime: string): string {
  const bin = atob(base64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return URL.createObjectURL(new Blob([bytes], { type: mime }));
}

export class FilaDeAudio {
  private pendentes = new Map<number, string>();
  private proxima = 1;
  private atual: HTMLAudioElement | null = null;
  private ouvinte: Ouvinte = () => {};
  private descartarTurno = false; // depois de interromper, o resto das frases deste turno é ignorado
  mudo = false;

  aoMudar(fn: Ouvinte): void {
    this.ouvinte = fn;
  }

  get tocando(): boolean {
    return this.atual !== null;
  }

  /** Um turno novo da persona recomeça a numeração em 1. */
  novoTurno(): void {
    this.interromper();
    this.proxima = 1;
    this.descartarTurno = false;
  }

  adicionar(seq: number, base64: string, mime: string): void {
    if (this.mudo || this.descartarTurno) return;
    this.pendentes.set(seq, base64ParaUrl(base64, mime));
    this.tocarProxima();
  }

  private tocarProxima(): void {
    if (this.atual) return;
    const url = this.pendentes.get(this.proxima);
    if (!url) return;
    this.pendentes.delete(this.proxima);
    this.proxima += 1;
    const audio = new Audio(url);
    this.atual = audio;
    this.ouvinte(true);
    const fim = () => {
      URL.revokeObjectURL(url);
      if (this.atual === audio) this.atual = null;
      if (this.pendentes.has(this.proxima)) this.tocarProxima();
      else this.ouvinte(false);
    };
    audio.onended = fim;
    audio.onerror = fim;
    audio.play().catch(fim);
  }

  /** Para a fala na hora (ex.: o candidato começou a responder). */
  interromper(): void {
    this.descartarTurno = true;
    if (this.atual) {
      this.atual.pause();
      this.atual = null;
    }
    this.pendentes.forEach((url) => URL.revokeObjectURL(url));
    this.pendentes.clear();
    this.ouvinte(false);
  }
}
