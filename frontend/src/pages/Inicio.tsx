import { useEffect, useState } from "react";
import { api, dataCurta, Etapa, mensagemDeErro, NOME_ETAPA, NOME_STATUS, Perfil, ResumoRevisao, Saude, SessaoResumo, TesteVoz } from "../api";
import { ir } from "../lib/nav";

const ETAPAS: { id: Etapa; titulo: string; quem: string; descricao: string }[] = [
  { id: "rh", titulo: "RH", quem: "Emma", descricao: "Trajetória, motivação, comportamento (STAR), expectativas." },
  { id: "tecnica", titulo: "Técnica", quem: "David", descricao: "Projetos a fundo, decisões, trade-offs, Java e sistemas." },
  { id: "final", titulo: "Final", quem: "David", descricao: "Liderança, impacto, cultura e as suas perguntas." },
];

function Avisos({ saude }: { saude: Saude }) {
  const avisos: string[] = [];
  if (saude.banco !== "ok") avisos.push(`Banco com problema: ${saude.banco}`);
  const precisa = new Set(Object.values(saude.modelos).map((m) => m.provedor));
  if (precisa.has("openai") && !saude.chaves_llm.openai) avisos.push("Falta OPENAI_API_KEY no .env: a entrevista não começa.");
  if (precisa.has("anthropic") && !saude.chaves_llm.anthropic) avisos.push("Falta ANTHROPIC_API_KEY no .env para os modelos Claude.");
  if (avisos.length === 0) return null;
  return (
    <div className="aviso-caixa">
      {avisos.map((a) => (
        <p key={a}>{a}</p>
      ))}
    </div>
  );
}

function EstadoDaVoz({ teste, testando, onTestar }: { teste: TesteVoz | null; testando: boolean; onTestar: () => void }) {
  if (!teste) return <p className="quieto pequeno">{testando ? "Testando a voz…" : ""}</p>;
  const linha = (rotulo: string, ok: boolean, provs: TesteVoz["tts"], seFalhar: string) => {
    const pronto = provs.find((p) => p.ok);
    return (
      <li className={ok ? "ok" : "falha"}>
        <strong>{rotulo}:</strong>{" "}
        {ok
          ? `pronta (${pronto?.nome})`
          : `${seFalhar} — ${provs.length ? provs.map((p) => `${p.nome}: ${p.detalhe}`).join("; ") : "nenhum provedor no .env"}`}
      </li>
    );
  };
  return (
    <ul className="estado-voz">
      {linha("Voz da persona", teste.tts_ok, teste.tts, "indisponível, a persona fala só em texto")}
      {linha("Transcrição da sua fala", teste.stt_ok, teste.stt, "indisponível, responda digitando")}
      <li>
        <button className="link" disabled={testando} onClick={onTestar}>
          {testando ? "Testando…" : "Testar a voz de novo"}
        </button>
      </li>
    </ul>
  );
}

export function Inicio() {
  const [etapa, setEtapa] = useState<Etapa>("rh");
  const [temas, setTemas] = useState(4);
  const [voz, setVoz] = useState(true);
  const [vozTocada, setVozTocada] = useState(false); // depois que você mexe, o teste não muda a sua escolha
  const [testeVoz, setTesteVoz] = useState<TesteVoz | null>(null);
  const [testando, setTestando] = useState(false);
  const [saude, setSaude] = useState<Saude | null>(null);
  const [perfil, setPerfil] = useState<Perfil | null>(null);
  const [revisao, setRevisao] = useState<ResumoRevisao | null>(null);
  const [sessoes, setSessoes] = useState<SessaoResumo[]>([]);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    api.saude().then(setSaude).catch((e) => setErro(mensagemDeErro(e)));
    api.perfil().then(setPerfil).catch(() => setPerfil(null));
    api.resumoRevisao().then(setRevisao).catch(() => setRevisao(null));
    api.sessoes().then(setSessoes).catch(() => setSessoes([]));
    testarVoz(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function testarVoz(forcar: boolean) {
    setTestando(true);
    api
      .vozTeste(forcar)
      .then((t) => setTesteVoz(t))
      .catch(() => setTesteVoz(null))
      .finally(() => setTestando(false));
  }

  useEffect(() => {
    if (testeVoz && !vozTocada) setVoz(testeVoz.tts_ok);
  }, [testeVoz, vozTocada]);

  const ativas = sessoes.filter((s) => s.status === "ativa");

  return (
    <div className="grade">
      <section className="cartao destaque">
        <h1>Nova entrevista</h1>
        {perfil ? (
          <p className="quieto">
            Para {perfil.nome} · {perfil.cargo_alvo || "cargo do perfil"} {perfil.nivel_alvo ? `(${perfil.nivel_alvo})` : ""}
          </p>
        ) : (
          <p className="quieto">Perfil não importado: as perguntas saem genéricas. Veja o README para importar.</p>
        )}
        {saude && <Avisos saude={saude} />}
        {erro && <div className="aviso-caixa erro">API fora do ar? {erro}</div>}

        <div className="etapas" role="radiogroup" aria-label="Etapa">
          {ETAPAS.map((e) => (
            <button
              key={e.id}
              role="radio"
              aria-checked={etapa === e.id}
              className={`etapa ${etapa === e.id ? "marcada" : ""}`}
              onClick={() => setEtapa(e.id)}
            >
              <strong>
                {e.titulo} <span className="quieto">com {e.quem}</span>
              </strong>
              <span>{e.descricao}</span>
            </button>
          ))}
        </div>

        <div className="linha">
          <label>
            Temas{" "}
            <select value={temas} onChange={(ev) => setTemas(Number(ev.target.value))}>
              {[2, 3, 4, 5, 6, 8].map((n) => (
                <option key={n} value={n}>
                  {n} {n <= 3 ? "(rápida)" : n >= 6 ? "(completa)" : ""}
                </option>
              ))}
            </select>
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={voz}
              onChange={(ev) => {
                setVozTocada(true);
                setVoz(ev.target.checked);
              }}
            />{" "}
            Persona fala em voz alta
          </label>
        </div>
        <EstadoDaVoz teste={testeVoz} testando={testando} onTestar={() => testarVoz(true)} />
        <button className="primario grande" onClick={() => ir(`/sessao?etapa=${etapa}&temas=${temas}&voz=${voz ? 1 : 0}`)}>
          Começar entrevista
        </button>
        <p className="quieto dica">
          Na sessão: segure a barra de espaço (ou o botão) enquanto responde e solte para enviar. Dá para digitar também.
        </p>
      </section>

      <section className="cartao">
        <h2>Revisão de hoje</h2>
        {revisao ? (
          <>
            <p className="numero">{revisao.na_fila_hoje}</p>
            <p className="quieto">
              cartões na fila · {revisao.revisados_hoje} revisados hoje · {revisao.total.ingles} de inglês e {revisao.total.qa} de Q&A
            </p>
            <button className="secundario" disabled={revisao.na_fila_hoje === 0} onClick={() => ir("/revisao")}>
              {revisao.na_fila_hoje === 0 ? "Nada para hoje" : "Revisar agora"}
            </button>
          </>
        ) : (
          <p className="quieto">Carregando…</p>
        )}
      </section>

      <section className="cartao">
        <h2>Últimas sessões</h2>
        {ativas.length > 0 && (
          <p className="aviso-linha">
            {ativas.length === 1 ? "Uma sessão ficou aberta" : `${ativas.length} sessões ficaram abertas`}:{" "}
            <a href={`#/relatorio/${ativas[0].id}`}>continuar ou encerrar</a>
          </p>
        )}
        {sessoes.length === 0 ? (
          <p className="quieto">Nenhuma ainda.</p>
        ) : (
          <ul className="lista-simples">
            {sessoes.slice(0, 5).map((s) => (
              <li key={s.id}>
                <a href={`#/relatorio/${s.id}`}>
                  {dataCurta(s.iniciada_em)} · {NOME_ETAPA[s.etapa ?? ""] ?? s.etapa}
                </a>{" "}
                <span className="quieto">
                  {s.status === "encerrada" ? `${s.veredito ?? ""} ${s.nota_geral != null ? s.nota_geral.toFixed(1).replace(".", ",") : ""}` : NOME_STATUS[s.status] ?? s.status}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
