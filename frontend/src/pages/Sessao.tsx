import { useCallback, useEffect, useRef, useState } from "react";
import { api, mensagemDeErro, NOME_ETAPA, NOME_PERSONA } from "../api";
import { FilaDeAudio } from "../lib/audioQueue";
import { Markdown } from "../lib/markdown";
import { ir } from "../lib/nav";
import { Gravador } from "../lib/recorder";

interface Metricas {
  duracao_s: number;
  palavras_por_minuto: number | null;
  pausas_longas: number | null; // null quando o STT não manda o tempo de cada palavra
  fillers_por_minuto: number | null;
  provedor: string;
  stt_ms: number;
}

function textoDasMetricas(m: Metricas): string {
  const partes: string[] = [];
  if (m.palavras_por_minuto != null) partes.push(`${Math.round(m.palavras_por_minuto)} palavras/min`);
  if (m.pausas_longas != null) partes.push(`${m.pausas_longas} pausa(s) longa(s)`);
  if (m.fillers_por_minuto != null) partes.push(`${m.fillers_por_minuto.toFixed(1).replace(".", ",")} hesitações/min`);
  partes.push(`${Math.round(m.duracao_s)} s`);
  return partes.join(" · ");
}

interface Msg {
  papel: "entrevistador" | "candidato";
  texto: string;
  aoVivo?: boolean; // persona ainda falando (tokens chegando)
  pendente?: boolean; // áudio do candidato ainda sendo transcrito
  metricas?: Metricas;
}

interface Aviso {
  codigo?: string; // "tts": a voz da persona caiu
  mensagem: string;
}

interface Latencia {
  stt_ms: number | null;
  primeiro_token_ms: number | null;
  primeiro_audio_ms: number | null;
  total_ms: number | null;
}

type Estado = "conectando" | "pensando" | "transcrevendo" | "sua_vez" | "gravando" | "fim" | "cancelada" | "desconectado" | "erro";

const ROTULO: Record<Estado, string> = {
  conectando: "Conectando…",
  pensando: "Pensando…",
  transcrevendo: "Transcrevendo sua resposta…",
  sua_vez: "Sua vez",
  gravando: "Gravando — solte para enviar",
  fim: "Entrevista encerrada",
  cancelada: "Encerrada sem avaliação",
  desconectado: "Conexão perdida",
  erro: "Não deu para começar",
};

function segundos(ms: number | null): string {
  return ms == null ? "—" : `${(ms / 1000).toFixed(1).replace(".", ",")} s`;
}

function emCampoDeTexto(alvo: EventTarget | null): boolean {
  const el = alvo as HTMLElement | null;
  return !!el && (el.tagName === "TEXTAREA" || el.tagName === "INPUT" || el.tagName === "SELECT" || el.isContentEditable);
}

export function Sessao({ params }: { params: URLSearchParams }) {
  const retomarId = params.get("retomar") ? Number(params.get("retomar")) : null;
  const etapaInicial = params.get("etapa") ?? "rh";
  const temas = Number(params.get("temas") ?? 4);
  const comVoz = params.get("voz") !== "0";

  const [mensagens, setMensagens] = useState<Msg[]>([]);
  const [estado, setEstado] = useState<Estado>("conectando");
  const [sessaoId, setSessaoId] = useState<number | null>(retomarId);
  const [persona, setPersona] = useState<string>("");
  const [etapa, setEtapa] = useState<string>(etapaInicial);
  const [falando, setFalando] = useState(false);
  const [latencia, setLatencia] = useState<Latencia | null>(null);
  const [avisos, setAvisos] = useState<Aviso[]>([]);
  const [vozLigada, setVozLigada] = useState(comVoz);
  const [menuFim, setMenuFim] = useState(false);
  const [avaliando, setAvaliando] = useState(false); // a avaliação final leva perto de 1 minuto
  const [erro, setErro] = useState<string | null>(null);
  const [avaliacao, setAvaliacao] = useState<string | null>(null);
  const [texto, setTexto] = useState("");
  const [micErro, setMicErro] = useState<string | null>(null);
  const [gravandoDesde, setGravandoDesde] = useState<number | null>(null);
  const [agora, setAgora] = useState(Date.now());

  const ws = useRef<WebSocket | null>(null);
  const fila = useRef(new FilaDeAudio());
  const gravador = useRef(new Gravador());
  const estadoRef = useRef<Estado>("conectando");
  const sessaoRef = useRef<number | null>(retomarId);
  const fimRef = useRef<HTMLDivElement | null>(null);

  const mudarEstado = useCallback((e: Estado) => {
    estadoRef.current = e;
    setEstado(e);
  }, []);

  const enviar = useCallback((msg: object) => {
    if (ws.current?.readyState === WebSocket.OPEN) ws.current.send(JSON.stringify(msg));
  }, []);

  const tirarPendente = () => setMensagens((ms) => ms.filter((m) => !m.pendente));

  const aoReceber = useCallback(
    (ev: MessageEvent) => {
      const m = JSON.parse(ev.data);
      switch (m.tipo) {
        case "sessao":
          sessaoRef.current = m.sessao_id;
          setSessaoId(m.sessao_id);
          setPersona(m.persona);
          if (m.etapa) setEtapa(m.etapa);
          break;
        case "historico":
          setMensagens(m.mensagens.map((x: Msg) => ({ papel: x.papel, texto: x.texto })));
          break;
        case "status":
          if (m.estado === "pensando") fila.current.novoTurno();
          mudarEstado(m.estado);
          break;
        case "transcricao":
          setMensagens((ms) => {
            const i = ms.findIndex((x) => x.pendente);
            const nova: Msg = { papel: "candidato", texto: m.texto, metricas: m.metricas };
            return i >= 0 ? [...ms.slice(0, i), nova, ...ms.slice(i + 1)] : [...ms, nova];
          });
          break;
        case "token":
          setMensagens((ms) => {
            const ultima = ms[ms.length - 1];
            if (ultima && ultima.papel === "entrevistador" && ultima.aoVivo) {
              return [...ms.slice(0, -1), { ...ultima, texto: ultima.texto + m.texto }];
            }
            return [...ms, { papel: "entrevistador", texto: m.texto, aoVivo: true }];
          });
          break;
        case "fala":
          setMensagens((ms) => {
            const i = ms.findIndex((x) => x.aoVivo);
            const nova: Msg = { papel: "entrevistador", texto: m.texto };
            return i >= 0 ? [...ms.slice(0, i), nova, ...ms.slice(i + 1)] : [...ms, nova];
          });
          break;
        case "audio":
          setAvisos((a) => a.filter((x) => x.codigo !== "tts")); // a voz voltou
          fila.current.adicionar(m.seq, m.dados, m.mime);
          break;
        case "sua_vez":
          setAvaliando(false);
          tirarPendente();
          mudarEstado("sua_vez");
          break;
        case "latencia":
          setLatencia(m);
          break;
        case "avaliacao":
          setAvaliacao(m.md);
          break;
        case "fim":
          mudarEstado("fim");
          break;
        case "aviso":
          setAvisos((a) => [...a.filter((x) => x.mensagem !== m.mensagem && (!m.codigo || x.codigo !== m.codigo)),
            { codigo: m.codigo, mensagem: m.mensagem }]);
          break;
        case "voz":
          setVozLigada(m.ligada);
          break;
        case "erro":
          tirarPendente();
          setErro(m.mensagem);
          if (sessaoRef.current === null) mudarEstado("erro");
          break;
        case "sessao_falhou":
          mudarEstado("erro");
          break;
      }
    },
    [mudarEstado],
  );

  const conectar = useCallback(
    (alvo: number | null) => {
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      const sock = new WebSocket(`${proto}://${window.location.host}/ws/entrevista`);
      ws.current = sock;
      mudarEstado("conectando");
      sock.onopen = () => {
        if (alvo) sock.send(JSON.stringify({ tipo: "retomar", sessao_id: alvo, voz: comVoz }));
        else sock.send(JSON.stringify({ tipo: "iniciar", etapa: etapaInicial, max_temas: temas, voz: comVoz }));
      };
      sock.onmessage = aoReceber;
      sock.onclose = () => {
        const final = ["fim", "erro", "cancelada"].includes(estadoRef.current);
        if (ws.current === sock && !final) {
          mudarEstado("desconectado");
        }
      };
    },
    [aoReceber, comVoz, etapaInicial, mudarEstado, temas],
  );

  // Conecta uma vez ao abrir a página; fecha tudo ao sair.
  useEffect(() => {
    const f = fila.current;
    const g = gravador.current;
    f.aoMudar(setFalando);
    conectar(retomarId);
    g.preparar().catch((e) => setMicErro(e instanceof Error ? e.message : String(e)));
    return () => {
      ws.current?.close();
      ws.current = null;
      f.interromper();
      g.fechar();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    fimRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [mensagens, estado]);

  useEffect(() => {
    if (gravandoDesde === null) return;
    const t = window.setInterval(() => setAgora(Date.now()), 200);
    return () => window.clearInterval(t);
  }, [gravandoDesde]);

  const comecarGravacao = useCallback(async () => {
    if (estadoRef.current !== "sua_vez") return;
    fila.current.interromper(); // responder corta a fala da persona
    try {
      await gravador.current.comecar();
      setMicErro(null);
      setErro(null);
      mudarEstado("gravando");
      setGravandoDesde(Date.now());
    } catch (e) {
      setMicErro(e instanceof Error ? e.message : String(e));
    }
  }, [mudarEstado]);

  const pararGravacao = useCallback(async () => {
    if (estadoRef.current !== "gravando") return;
    setGravandoDesde(null);
    const g = await gravador.current.parar();
    if (!g) {
      mudarEstado("sua_vez");
      setErro("Gravação curta demais: segure enquanto fala e solte no fim da resposta.");
      return;
    }
    setMensagens((ms) => [...ms, { papel: "candidato", texto: "Transcrevendo…", pendente: true }]);
    mudarEstado("transcrevendo");
    enviar({ tipo: "audio", mime: g.mime, dados: g.base64 });
  }, [enviar, mudarEstado]);

  // Barra de espaço = push-to-talk (fora dos campos de texto).
  useEffect(() => {
    const desce = (e: KeyboardEvent) => {
      if (e.code !== "Space" || e.repeat || emCampoDeTexto(e.target)) return;
      e.preventDefault();
      void comecarGravacao();
    };
    const sobe = (e: KeyboardEvent) => {
      if (e.code !== "Space" || emCampoDeTexto(e.target)) return;
      e.preventDefault();
      void pararGravacao();
    };
    window.addEventListener("keydown", desce);
    window.addEventListener("keyup", sobe);
    return () => {
      window.removeEventListener("keydown", desce);
      window.removeEventListener("keyup", sobe);
    };
  }, [comecarGravacao, pararGravacao]);

  const enviarTexto = () => {
    const t = texto.trim();
    if (!t || estadoRef.current !== "sua_vez") return;
    fila.current.interromper();
    setMensagens((ms) => [...ms, { papel: "candidato", texto: t }]);
    setTexto("");
    setErro(null);
    mudarEstado("pensando");
    enviar({ tipo: "texto", texto: t });
  };

  const encerrarEAvaliar = () => {
    setMenuFim(false);
    setAvaliando(true);
    fila.current.interromper();
    mudarEstado("pensando");
    enviar({ tipo: "encerrar" });
  };

  const fecharConexao = () => {
    const sock = ws.current;
    ws.current = null; // o onclose não marca "desconectado"
    sock?.close();
    fila.current.interromper();
  };

  // Só encerrar: sem avaliação e sem custo. Pelo REST, para funcionar mesmo com a persona no meio de uma fala.
  const soEncerrar = async () => {
    setMenuFim(false);
    const id = sessaoRef.current;
    try {
      if (id) await api.cancelar(id);
      fecharConexao();
      mudarEstado("cancelada");
    } catch (e) {
      setErro(mensagemDeErro(e));
    }
  };

  // Recomeçar: descarta esta sessão (sem avaliação) e abre outra com as mesmas opções.
  const recomecar = async () => {
    setMenuFim(false);
    const id = sessaoRef.current;
    if (id && !["fim", "cancelada"].includes(estadoRef.current)) await api.cancelar(id).catch(() => undefined);
    fecharConexao();
    ir(`/sessao?etapa=${etapa}&temas=${temas}&voz=${vozLigada ? 1 : 0}&n=${Date.now()}`);
  };

  const alternarVoz = () => {
    const ligada = !vozLigada;
    setVozLigada(ligada);
    fila.current.mudo = !ligada;
    if (!ligada) fila.current.interromper();
    setAvisos((a) => a.filter((x) => x.codigo !== "tts"));
    enviar({ tipo: "voz", ligada });
  };

  const podeResponder = estado === "sua_vez" || estado === "gravando";
  const emAndamento = !["fim", "cancelada", "erro"].includes(estado);
  const nomePersona = NOME_PERSONA[persona] ?? (persona || "Entrevistador");
  const latenciaPersona = latencia?.primeiro_audio_ms ?? latencia?.primeiro_token_ms ?? null;

  return (
    <div className="sessao">
      <div className="sessao-barra">
        <div>
          <strong>
            {nomePersona} · {NOME_ETAPA[etapa] ?? etapa}
          </strong>
          {sessaoId && <span className="quieto"> · sessão {sessaoId}</span>}
        </div>
        <span className={`estado estado-${estado}`}>
          {falando && estado === "sua_vez"
            ? `${nomePersona} falando…`
            : avaliando && estado === "pensando"
              ? "Avaliando a entrevista (cerca de 1 minuto)…"
              : ROTULO[estado]}
        </span>
        {emAndamento && (
          <>
            <button className="secundario" onClick={alternarVoz} title="Liga ou desliga a voz da persona nesta sessão">
              {vozLigada ? "Voz: ligada" : "Voz: desligada"}
            </button>
            <button className={menuFim ? "primario" : "secundario"} onClick={() => setMenuFim(!menuFim)}>
              Encerrar…
            </button>
          </>
        )}
      </div>

      {menuFim && emAndamento && (
        <div className="cartao menu-fim">
          <button className="opcao" disabled={estado !== "sua_vez" || !sessaoId} onClick={encerrarEAvaliar}>
            <strong>Encerrar e avaliar</strong>
            <span>Relatório completo e cartões de revisão. Usa o modelo de avaliação (alguns centavos).</span>
          </button>
          <button className="opcao" disabled={!sessaoId} onClick={soEncerrar}>
            <strong>Só encerrar</strong>
            <span>Sem avaliação e sem custo. As respostas e as correções já feitas ficam salvas.</span>
          </button>
          <button className="opcao" onClick={recomecar}>
            <strong>Recomeçar do zero</strong>
            <span>Descarta esta sessão (sem avaliação) e abre outra com as mesmas opções.</span>
          </button>
          <button className="link" onClick={() => setMenuFim(false)}>
            Voltar à entrevista
          </button>
        </div>
      )}

      {avisos.map((a) => (
        <div key={a.mensagem} className="aviso-caixa">
          {a.mensagem}
          {a.codigo === "tts" && (
            <div className="linha">
              <button className="secundario" onClick={alternarVoz}>
                Desligar a voz e seguir
              </button>
              <button className="secundario" onClick={recomecar}>
                Recomeçar
              </button>
            </div>
          )}
        </div>
      ))}
      {micErro && <div className="aviso-caixa">Microfone indisponível ({micErro}). Responda digitando.</div>}

      <div className="conversa">
        {mensagens.length === 0 && emAndamento && <p className="quieto centro">{nomePersona} está preparando a entrevista…</p>}
        {mensagens.map((m, i) => (
          <div key={i} className={`bolha ${m.papel} ${m.pendente ? "pendente" : ""}`}>
            <div className="quem">{m.papel === "entrevistador" ? nomePersona : "Você"}</div>
            <div className="texto">
              {m.texto}
              {m.aoVivo && <span className="cursor">▍</span>}
            </div>
            {m.metricas && <div className="metricas">{textoDasMetricas(m.metricas)}</div>}
          </div>
        ))}
        {erro && <div className="aviso-caixa erro">{erro}</div>}
        {estado === "fim" && (
          <div className="cartao fim">
            <h2>Entrevista encerrada</h2>
            {avaliacao ? <Markdown texto={avaliacao.split("\n").slice(0, 14).join("\n")} /> : <p>Avaliação pronta.</p>}
            <div className="linha">
              <button className="primario" onClick={() => ir(`/relatorio/${sessaoId}`)}>
                Ver relatório completo
              </button>
              <button className="secundario" onClick={recomecar}>
                Outra entrevista igual
              </button>
            </div>
          </div>
        )}
        {estado === "cancelada" && (
          <div className="cartao fim">
            <h2>Sessão encerrada sem avaliação</h2>
            <p className="quieto">As respostas e as correções já feitas ficaram salvas; esta sessão não gera cartões de revisão.</p>
            <div className="linha">
              <button className="primario" onClick={recomecar}>
                Recomeçar com as mesmas opções
              </button>
              <button className="secundario" onClick={() => ir("/")}>
                Início
              </button>
              {sessaoId && (
                <button className="link" onClick={() => ir(`/relatorio/${sessaoId}`)}>
                  Ver a sessão
                </button>
              )}
            </div>
          </div>
        )}
        {estado === "erro" && (
          <div className="cartao">
            <p>
              {sessaoId
                ? "A sessão parou por causa do erro acima. O que você já respondeu ficou salvo."
                : "A entrevista não começou por causa do erro acima."}
            </p>
            <div className="linha">
              <button className="primario" onClick={recomecar}>
                Recomeçar
              </button>
              <button className="secundario" onClick={() => ir("/")}>
                Voltar ao início
              </button>
              {sessaoId && (
                <button className="secundario" onClick={() => ir(`/relatorio/${sessaoId}`)}>
                  Ver a sessão
                </button>
              )}
            </div>
          </div>
        )}
        {estado === "desconectado" && (
          <div className="aviso-caixa">
            A conexão caiu. A sessão continua salva.{" "}
            <button className="secundario" onClick={() => conectar(sessaoRef.current)}>
              Reconectar
            </button>{" "}
            <button className="link" onClick={recomecar}>
              Recomeçar do zero
            </button>
          </div>
        )}
        <div ref={fimRef} />
      </div>

      {emAndamento && (
        <div className="controles">
          <div className="controles-in">
            <button
              className={`falar ${estado === "gravando" ? "gravando" : ""}`}
              disabled={!podeResponder || !!micErro}
              onPointerDown={(e) => {
                e.preventDefault();
                void comecarGravacao();
              }}
              onPointerUp={() => void pararGravacao()}
              onPointerLeave={() => void pararGravacao()}
              onContextMenu={(e) => e.preventDefault()}
            >
              {estado === "gravando"
                ? `Gravando ${gravandoDesde ? Math.floor((agora - gravandoDesde) / 1000) : 0} s — solte para enviar`
                : "Segure ESPAÇO (ou este botão) para responder"}
            </button>
            <div className="digitar">
              <textarea
                placeholder="Ou digite a resposta (Enter envia, Shift+Enter quebra linha)"
                value={texto}
                disabled={!podeResponder}
                onChange={(e) => setTexto(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    enviarTexto();
                  }
                }}
              />
              <button className="secundario" disabled={!podeResponder || !texto.trim()} onClick={enviarTexto}>
                Enviar
              </button>
            </div>
            <div className="quieto rodape-sessao">
              {falando && (
                <button className="link" onClick={() => fila.current.interromper()}>
                  Pular a fala
                </button>
              )}
              {latenciaPersona != null && (
                <span title="Do fim da sua resposta até a persona começar a falar (meta: 3,5 s)">
                  Última resposta da persona em {segundos(latenciaPersona)}
                  {latencia?.stt_ms != null ? ` (transcrição ${segundos(latencia.stt_ms)})` : ""}
                </span>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
