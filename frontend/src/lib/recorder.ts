// Push-to-talk: grava enquanto a tecla ou o botão estiver pressionado e devolve o áudio em base64.

export interface Gravacao {
  mime: string;
  base64: string;
  duracaoMs: number;
}

const MIMES = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];
export const DURACAO_MINIMA_MS = 500;

function blobParaBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const leitor = new FileReader();
    leitor.onload = () => {
      const url = String(leitor.result);
      resolve(url.slice(url.indexOf(",") + 1));
    };
    leitor.onerror = () => reject(leitor.error);
    leitor.readAsDataURL(blob);
  });
}

export class Gravador {
  private stream: MediaStream | null = null;
  private rec: MediaRecorder | null = null;
  private partes: Blob[] = [];
  private inicio = 0;

  get gravando(): boolean {
    return this.rec !== null && this.rec.state === "recording";
  }

  /** Pede o microfone uma vez e mantém aberto; a primeira chamada mostra o pedido de permissão. */
  async preparar(): Promise<void> {
    if (this.stream) return;
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error("Este navegador não dá acesso ao microfone (use Chrome ou Edge em http://localhost).");
    }
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
    });
  }

  async comecar(): Promise<void> {
    await this.preparar();
    if (this.gravando || !this.stream) return;
    const mime = MIMES.find((m) => MediaRecorder.isTypeSupported(m)) ?? "";
    this.rec = new MediaRecorder(this.stream, mime ? { mimeType: mime } : undefined);
    this.partes = [];
    this.rec.ondataavailable = (e) => {
      if (e.data.size > 0) this.partes.push(e.data);
    };
    this.inicio = performance.now();
    this.rec.start();
  }

  /** Para e devolve o áudio; null se a fala foi curta demais (toque acidental). */
  async parar(): Promise<Gravacao | null> {
    const rec = this.rec;
    if (!rec || rec.state === "inactive") return null;
    const duracaoMs = performance.now() - this.inicio;
    await new Promise<void>((resolve) => {
      rec.onstop = () => resolve();
      rec.stop();
    });
    this.rec = null;
    if (duracaoMs < DURACAO_MINIMA_MS) return null;
    const blob = new Blob(this.partes, { type: rec.mimeType || "audio/webm" });
    return { mime: blob.type || "audio/webm", base64: await blobParaBase64(blob), duracaoMs };
  }

  fechar(): void {
    this.rec?.state === "recording" && this.rec.stop();
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    this.rec = null;
  }
}
