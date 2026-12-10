import { useEffect, useState } from "react";
import { api, dataCurta, mensagemDeErro, NOME_ETAPA, NOME_PERSONA, SessaoResumo } from "../api";

const STATUS: Record<string, string> = { ativa: "aberta", encerrada: "avaliada", erro: "parou com erro" };

export function Historico() {
  const [sessoes, setSessoes] = useState<SessaoResumo[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    api.sessoes().then(setSessoes).catch((e) => setErro(mensagemDeErro(e)));
  }, []);

  if (erro) return <div className="aviso-caixa erro">{erro}</div>;
  if (!sessoes) return <p className="quieto">Carregando…</p>;

  const avaliadas = sessoes.filter((s) => s.nota_geral != null);
  const media = avaliadas.length ? avaliadas.reduce((a, s) => a + (s.nota_geral ?? 0), 0) / avaliadas.length : null;

  return (
    <div>
      <h1>Histórico</h1>
      <p className="quieto">
        {sessoes.length} sessões · {avaliadas.length} avaliadas
        {media != null && ` · nota média ${media.toFixed(1).replace(".", ",")}`}
      </p>
      {sessoes.length === 0 ? (
        <p>
          Nenhuma sessão ainda. <a href="#/">Começar a primeira</a>.
        </p>
      ) : (
        <table className="tabela">
          <thead>
            <tr>
              <th>Quando</th>
              <th>Etapa</th>
              <th>Com</th>
              <th>Situação</th>
              <th>Veredito</th>
              <th className="num">Nota</th>
            </tr>
          </thead>
          <tbody>
            {sessoes.map((s) => (
              <tr key={s.id} onClick={() => (window.location.hash = `/relatorio/${s.id}`)}>
                <td>
                  <a href={`#/relatorio/${s.id}`}>{dataCurta(s.iniciada_em)}</a>
                </td>
                <td>{NOME_ETAPA[s.etapa ?? ""] ?? s.etapa}</td>
                <td>{NOME_PERSONA[s.persona ?? ""] ?? s.persona}</td>
                <td className={`st-${s.status}`}>{STATUS[s.status] ?? s.status}</td>
                <td>{s.veredito ?? "—"}</td>
                <td className="num">{s.nota_geral != null ? s.nota_geral.toFixed(1).replace(".", ",") : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
