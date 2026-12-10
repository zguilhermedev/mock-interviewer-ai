import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, UsoMes } from "./api";
import { Golden } from "./pages/Golden";
import { Historico } from "./pages/Historico";
import { Inicio } from "./pages/Inicio";
import { Relatorio } from "./pages/Relatorio";
import { Revisao } from "./pages/Revisao";
import { Sessao } from "./pages/Sessao";
import "./styles.css";

// Rotas por hash (#/revisao), para o FastAPI servir um index.html só.
export interface Rota {
  pagina: string;
  id: number | null;
  params: URLSearchParams;
}

function lerRota(): Rota {
  const hash = window.location.hash.replace(/^#\/?/, "");
  const [caminho, query = ""] = hash.split("?");
  const [pagina = "", id] = caminho.split("/");
  return { pagina, id: id ? Number(id) : null, params: new URLSearchParams(query) };
}

function Gasto() {
  const [uso, setUso] = useState<UsoMes | null>(null);
  useEffect(() => {
    api.uso().then(setUso).catch(() => setUso(null));
    const t = window.setInterval(() => api.uso().then(setUso).catch(() => {}), 60_000);
    return () => window.clearInterval(t);
  }, []);
  if (!uso) return null;
  const pct = Math.min(100, Math.round((uso.gasto_usd / uso.limite_usd) * 100));
  return (
    <span className={`gasto gasto-${uso.nivel}`} title="Gasto do mês com LLM e voz, contra o teto do .env">
      US$ {uso.gasto_usd.toFixed(2)} de {uso.limite_usd.toFixed(0)} · {pct}%
    </span>
  );
}

function App() {
  const [rota, setRota] = useState<Rota>(lerRota);
  useEffect(() => {
    const aoMudar = () => setRota(lerRota());
    window.addEventListener("hashchange", aoMudar);
    return () => window.removeEventListener("hashchange", aoMudar);
  }, []);

  const emSessao = rota.pagina === "sessao";
  const link = (pagina: string, rotulo: string) => (
    <a href={`#/${pagina}`} className={rota.pagina === pagina ? "ativo" : ""}>
      {rotulo}
    </a>
  );

  let conteudo;
  if (rota.pagina === "sessao") conteudo = <Sessao key={window.location.hash} params={rota.params} />;
  else if (rota.pagina === "relatorio" && rota.id) conteudo = <Relatorio key={rota.id} id={rota.id} />;
  else if (rota.pagina === "revisao") conteudo = <Revisao />;
  else if (rota.pagina === "historico") conteudo = <Historico />;
  else if (rota.pagina === "golden") conteudo = <Golden />;
  else conteudo = <Inicio />;

  return (
    <>
      <header className="topo">
        <div className="topo-in">
          <a href="#/" className="marca">
            Mock Interviewer
          </a>
          {!emSessao && (
            <nav>
              {link("", "Início")}
              {link("revisao", "Revisão")}
              {link("historico", "Histórico")}
              {link("golden", "Golden set")}
            </nav>
          )}
          <Gasto />
        </div>
      </header>
      <main className={emSessao ? "principal sessao-main" : "principal"}>{conteudo}</main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
