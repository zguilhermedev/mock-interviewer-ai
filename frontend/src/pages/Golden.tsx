import { useEffect, useMemo, useState } from "react";
import { api, ErroEsperado, GoldenItem, mensagemDeErro, TIPOS_DE_ERRO } from "../api";

// Marca na resposta os trechos que têm erro esperado.
function RespostaMarcada({ texto, erros }: { texto: string; erros: ErroEsperado[] }) {
  const partes = useMemo(() => {
    const baixo = texto.toLowerCase();
    const faixas: [number, number][] = [];
    for (const e of erros) {
      const i = baixo.indexOf(e.trecho.toLowerCase());
      if (i >= 0) faixas.push([i, i + e.trecho.length]);
    }
    faixas.sort((a, b) => a[0] - b[0]);
    const saida: { t: string; marcado: boolean }[] = [];
    let pos = 0;
    for (const [ini, fim] of faixas) {
      if (ini < pos) continue;
      if (ini > pos) saida.push({ t: texto.slice(pos, ini), marcado: false });
      saida.push({ t: texto.slice(ini, fim), marcado: true });
      pos = fim;
    }
    saida.push({ t: texto.slice(pos), marcado: false });
    return saida;
  }, [texto, erros]);
  return (
    <p className="resposta-golden">
      {partes.map((p, i) => (p.marcado ? <mark key={i}>{p.t}</mark> : <span key={i}>{p.t}</span>))}
    </p>
  );
}

const VAZIO: ErroEsperado = { trecho: "", correcao: "", tipo: "Tempo verbal", explicacao: "" };

function Item({ item, onSalvo }: { item: GoldenItem; onSalvo: (i: GoldenItem) => void }) {
  const [novo, setNovo] = useState<ErroEsperado | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const salvar = async (corpo: Parameters<typeof api.atualizarGolden>[1]) => {
    setOcupado(true);
    setErro(null);
    try {
      onSalvo(await api.atualizarGolden(item.id, corpo));
      return true;
    } catch (e) {
      setErro(mensagemDeErro(e));
      return false;
    } finally {
      setOcupado(false);
    }
  };

  const remover = (i: number) => salvar({ erros_esperados: item.erros_esperados.filter((_, j) => j !== i), status: "pendente" });
  const adicionar = async () => {
    if (!novo || !novo.trecho.trim() || !novo.correcao.trim()) return;
    if (await salvar({ erros_esperados: [...item.erros_esperados, { ...novo, trecho: novo.trecho.trim() }], status: "pendente" })) setNovo(null);
  };

  return (
    <section className={`cartao golden st-${item.status}`}>
      <div className="cartao-topo">
        <span className="selo">{item.origem === "sessao" ? "sua resposta" : "sintética"}</span>
        <span className="quieto">{item.chave}</span>
        {item.status === "revisado" && <span className="selo ok">revisado</span>}
        {item.status === "descartado" && <span className="selo dificil">descartado</span>}
      </div>
      <p className="quieto pequeno">{item.pergunta}</p>
      <RespostaMarcada texto={item.resposta} erros={item.erros_esperados} />

      {item.erros_esperados.length === 0 ? (
        <p className="quieto">Sem erros esperados: a análise não deveria corrigir nada nesta resposta.</p>
      ) : (
        <ul className="correcoes">
          {item.erros_esperados.map((e, i) => (
            <li key={i}>
              <span className="errado">{e.trecho}</span> → <span className="certo">{e.correcao}</span>
              <span className="quieto">
                {" "}
                · {e.tipo}
                {e.explicacao ? `: ${e.explicacao}` : ""}
              </span>{" "}
              <button className="link" disabled={ocupado} onClick={() => remover(i)} title="Não é erro: tirar da lista">
                não é erro
              </button>
            </li>
          ))}
        </ul>
      )}

      {novo ? (
        <div className="novo-erro">
          <input type="text" placeholder="Trecho com erro (copie da resposta)" value={novo.trecho} onChange={(e) => setNovo({ ...novo, trecho: e.target.value })} />
          <input type="text" placeholder="Correção" value={novo.correcao} onChange={(e) => setNovo({ ...novo, correcao: e.target.value })} />
          <select value={novo.tipo} onChange={(e) => setNovo({ ...novo, tipo: e.target.value })}>
            {TIPOS_DE_ERRO.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
          <input type="text" placeholder="Por quê (opcional)" value={novo.explicacao} onChange={(e) => setNovo({ ...novo, explicacao: e.target.value })} />
          <div className="linha">
            <button className="secundario" disabled={ocupado} onClick={adicionar}>
              Adicionar
            </button>
            <button className="link" onClick={() => setNovo(null)}>
              Cancelar
            </button>
          </div>
        </div>
      ) : (
        <button className="link" onClick={() => setNovo({ ...VAZIO })}>
          + faltou um erro
        </button>
      )}

      {erro && <div className="aviso-caixa erro">{erro}</div>}

      <div className="linha">
        {item.status !== "revisado" && (
          <button className="primario" disabled={ocupado} onClick={() => salvar({ status: "revisado" })}>
            Confere
          </button>
        )}
        {item.status !== "pendente" && (
          <button className="secundario" disabled={ocupado} onClick={() => salvar({ status: "pendente" })}>
            Reabrir
          </button>
        )}
        {item.status !== "descartado" && (
          <button className="link" disabled={ocupado} onClick={() => salvar({ status: "descartado" })} title="A resposta não serve para medir (ex.: transcrição ruim demais)">
            Descartar esta resposta
          </button>
        )}
      </div>
    </section>
  );
}

export function Golden() {
  const [itens, setItens] = useState<GoldenItem[] | null>(null);
  const [filtro, setFiltro] = useState<"pendente" | "todos">("pendente");
  const [erro, setErro] = useState<string | null>(null);
  const [importando, setImportando] = useState(false);

  const carregar = () => api.golden().then(setItens).catch((e) => setErro(mensagemDeErro(e)));
  useEffect(() => {
    carregar();
  }, []);

  const importar = async () => {
    setImportando(true);
    try {
      await api.importarGolden();
      await carregar();
    } catch (e) {
      setErro(mensagemDeErro(e));
    } finally {
      setImportando(false);
    }
  };

  if (erro && !itens) return <div className="aviso-caixa erro">{erro}</div>;
  if (!itens) return <p className="quieto">Carregando…</p>;

  const revisados = itens.filter((i) => i.status === "revisado").length;
  const validos = itens.filter((i) => i.status !== "descartado").length;
  const visiveis = filtro === "pendente" ? itens.filter((i) => i.status === "pendente") : itens;

  return (
    <div className="revisao">
      <h1>Golden set</h1>
      <p className="quieto">
        Cada resposta traz os erros de inglês que a análise deveria apontar, anotados pelo Claude. Confira cada uma: se algo marcado não é
        erro, tire; se faltou um erro, adicione; se está certo, clique em <strong>Confere</strong>. Pontuação, maiúsculas, ortografia e
        erros de transcrição não contam. Os evals usam só as respostas conferidas.
      </p>
      <div className="progresso">
        <span>
          {revisados} de {validos} conferidas
        </span>
        <div className="barra">
          <div style={{ width: `${validos ? (revisados / validos) * 100 : 0}%` }} />
        </div>
        <select value={filtro} onChange={(e) => setFiltro(e.target.value as "pendente" | "todos")}>
          <option value="pendente">só as pendentes</option>
          <option value="todos">todas</option>
        </select>
      </div>
      {erro && <div className="aviso-caixa erro">{erro}</div>}
      {itens.length === 0 && (
        <section className="cartao">
          <p>O golden set ainda não foi importado.</p>
          <button className="primario" disabled={importando} onClick={importar}>
            {importando ? "Importando…" : "Importar agora"}
          </button>
        </section>
      )}
      {itens.length > 0 && visiveis.length === 0 && <p className="quieto">Nenhuma pendente. Rode os evals (veja docs/evals.md).</p>}
      {visiveis.map((i) => (
        <Item key={i.id} item={i} onSalvo={(novo) => setItens((xs) => (xs ?? []).map((x) => (x.id === novo.id ? novo : x)))} />
      ))}
    </div>
  );
}
