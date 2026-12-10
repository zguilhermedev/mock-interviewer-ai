import { useCallback, useEffect, useState } from "react";
import { api, CartaoFila, Exercicio, mensagemDeErro, Nota, ResultadoRevisao, ResumoRevisao } from "../api";

const NOTAS: { id: Nota; rotulo: string; dica: string }[] = [
  { id: "errei", rotulo: "Errei", dica: "volta amanhã" },
  { id: "parcial", rotulo: "Parcial", dica: "desce uma caixa" },
  { id: "bom", rotulo: "Bom", dica: "sobe uma caixa" },
  { id: "facil", rotulo: "Fácil", dica: "sobe duas" },
];

const NOME_NOTA: Record<Nota, string> = { errei: "Errei", parcial: "Parcial", bom: "Bom", facil: "Fácil" };

function BotoesDeNota({ onNota, ocupado }: { onNota: (n: Nota) => void; ocupado: boolean }) {
  return (
    <div className="notas">
      {NOTAS.map((n) => (
        <button key={n.id} className={`nota nota-${n.id}`} disabled={ocupado} onClick={() => onNota(n.id)}>
          {n.rotulo}
          <span>{n.dica}</span>
        </button>
      ))}
    </div>
  );
}

function ErrosFrequentes({ resumo }: { resumo: ResumoRevisao }) {
  if (resumo.erros_frequentes.length === 0) return null;
  return (
    <section className="cartao">
      <h2>Seus erros mais frequentes</h2>
      <ul className="correcoes">
        {resumo.erros_frequentes.map((e) => (
          <li key={e.id}>
            <strong>{e.vezes}×</strong> {e.regra}
            <br />
            <span className="errado">{e.exemplo_errado}</span> → <span className="certo">{e.exemplo_certo}</span>
            {e.status === "reincidente" && <span className="selo">voltou</span>}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function Revisao() {
  const [fila, setFila] = useState<CartaoFila[] | null>(null);
  const [resumo, setResumo] = useState<ResumoRevisao | null>(null);
  const [i, setI] = useState(0);
  const [ex, setEx] = useState<Exercicio | null>(null);
  const [resposta, setResposta] = useState("");
  const [mostrarResposta, setMostrarResposta] = useState(false);
  const [resultado, setResultado] = useState<ResultadoRevisao | null>(null);
  const [discordar, setDiscordar] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [feitos, setFeitos] = useState(0);

  useEffect(() => {
    api.fila().then(setFila).catch((e) => setErro(mensagemDeErro(e)));
    api.resumoRevisao().then(setResumo).catch(() => setResumo(null));
  }, []);

  const atual = fila && i < fila.length ? fila[i] : null;

  useEffect(() => {
    if (!atual) return;
    setEx(null);
    setResposta("");
    setMostrarResposta(false);
    setResultado(null);
    setDiscordar(false);
    setErro(null);
    api.exercicio(atual.id).then(setEx).catch((e) => setErro(mensagemDeErro(e)));
  }, [atual]);

  const corrigirComIA = async () => {
    if (!ex || !resposta.trim()) return;
    setOcupado(true);
    setErro(null);
    try {
      setResultado(await api.responder(ex.cartao_id, { resposta, enunciado: ex.enunciado, esperado: ex.esperado }));
      setFeitos((f) => f + 1);
    } catch (e) {
      setErro(mensagemDeErro(e));
      setMostrarResposta(true); // sem IA (ex.: teto do mês), segue com a nota manual
    } finally {
      setOcupado(false);
    }
  };

  const darNota = useCallback(
    async (nota: Nota) => {
      if (!ex) return;
      setOcupado(true);
      setErro(null);
      try {
        if (resultado) await api.desfazer(ex.cartao_id); // trocar a nota que a IA deu
        else setFeitos((f) => f + 1);
        const r = await api.responder(ex.cartao_id, { nota, esperado: ex.esperado });
        setResultado(resultado ? { ...resultado, ...r } : r);
        setDiscordar(false);
      } catch (e) {
        setErro(mensagemDeErro(e));
      } finally {
        setOcupado(false);
      }
    },
    [ex, resultado],
  );

  if (erro && !fila) return <div className="aviso-caixa erro">{erro}</div>;
  if (!fila) return <p className="quieto">Carregando…</p>;

  if (!atual) {
    return (
      <div className="revisao">
        <section className="cartao destaque">
          <h1>{feitos > 0 ? "Fila de hoje concluída" : "Nada para revisar hoje"}</h1>
          <p className="quieto">
            {feitos > 0
              ? `${feitos} cartão(ões) revisados. Os próximos voltam conforme a caixa de cada um.`
              : "Os cartões de inglês nascem dos erros das suas entrevistas; os de Q&A vêm do baralho importado."}
          </p>
          <a href="#/">Voltar ao início</a>
        </section>
        {resumo && <ErrosFrequentes resumo={resumo} />}
      </div>
    );
  }

  return (
    <div className="revisao">
      <div className="progresso">
        <span>
          Cartão {i + 1} de {fila.length}
        </span>
        <div className="barra">
          <div style={{ width: `${(i / fila.length) * 100}%` }} />
        </div>
      </div>

      <section className="cartao destaque">
        <div className="cartao-topo">
          <span className="selo">{atual.tipo === "ingles" ? "Inglês" : "Q&A"}</span>
          <span className="quieto">{atual.tema}</span>
          <span className="quieto">caixa {atual.caixa}</span>
          {ex?.dificil && <span className="selo dificil">difícil</span>}
          {ex?.variante && <span className="selo">frase nova</span>}
        </div>

        {!ex ? (
          <p className="quieto">{erro ? "" : "Preparando o exercício…"}</p>
        ) : (
          <>
            <p className="enunciado">{ex.enunciado}</p>
            <textarea
              className="resposta-revisao"
              placeholder={ex.tipo === "ingles" ? "Escreva a frase corrigida" : "Responda em inglês, como numa entrevista"}
              value={resposta}
              disabled={!!resultado}
              onChange={(e) => setResposta(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) void corrigirComIA();
              }}
            />
            {!resultado && !mostrarResposta && (
              <div className="linha">
                <button className="primario" disabled={ocupado || !resposta.trim()} onClick={corrigirComIA}>
                  {ocupado ? "Corrigindo…" : "Corrigir com IA"}
                </button>
                <button className="secundario" disabled={ocupado} onClick={() => setMostrarResposta(true)}>
                  Ver resposta e dar a nota (sem custo)
                </button>
              </div>
            )}
          </>
        )}

        {erro && <div className="aviso-caixa erro">{erro}</div>}

        {ex && mostrarResposta && !resultado && (
          <div className="gabarito">
            <p className="quieto">Resposta esperada</p>
            <p className="certo">{ex.esperado ?? "—"}</p>
            <p className="quieto">Como foi?</p>
            <BotoesDeNota onNota={darNota} ocupado={ocupado} />
          </div>
        )}

        {resultado && (
          <div className="gabarito">
            <p>
              Nota: <strong>{NOME_NOTA[resultado.nota]}</strong> · vai para a caixa {resultado.caixa} · volta em{" "}
              {resultado.intervalo_dias} dia(s)
            </p>
            {resultado.certo && (
              <p>
                <strong>Certo:</strong> {resultado.certo}
              </p>
            )}
            {resultado.faltou && (
              <p>
                <strong>Faltou:</strong> {resultado.faltou}
              </p>
            )}
            {resultado.errado && (
              <p>
                <strong>Errado:</strong> {resultado.errado}
              </p>
            )}
            <p className="quieto">Resposta ideal</p>
            <p className="certo">{resultado.resposta_ideal ?? resultado.resposta_modelo ?? "—"}</p>
            {discordar ? (
              <BotoesDeNota onNota={darNota} ocupado={ocupado} />
            ) : (
              <div className="linha">
                <button className="primario" onClick={() => setI(i + 1)}>
                  Próximo
                </button>
                {resultado.certo !== undefined && (
                  <button className="link" onClick={() => setDiscordar(true)}>
                    Discordo da nota
                  </button>
                )}
              </div>
            )}
          </div>
        )}
      </section>
      {resumo && i === 0 && <ErrosFrequentes resumo={resumo} />}
    </div>
  );
}
