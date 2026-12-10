import { useEffect, useState } from "react";
import { api, dataCurta, mensagemDeErro, NOME_ETAPA, NOME_PERSONA, SessaoDetalhe, TurnoOut } from "../api";
import { Markdown } from "../lib/markdown";
import { ir } from "../lib/nav";

function fmt(n: number, casas = 0): string {
  return n.toFixed(casas).replace(".", ",");
}

function Indicador({ rotulo, valor, nota }: { rotulo: string; valor: string; nota?: string }) {
  return (
    <div className="indicador">
      <span className="quieto">{rotulo}</span>
      <strong>{valor}</strong>
      {nota && <span className="quieto pequeno">{nota}</span>}
    </div>
  );
}

function Resposta({ t, pergunta, n }: { t: TurnoOut; pergunta: string; n: number }) {
  const a = t.analise;
  const qtd = a ? a.erros.length + a.pouco_natural.length : 0;
  return (
    <details className="resposta">
      <summary>
        <span>
          Resposta {n}: <span className="quieto">{pergunta.slice(0, 90)}{pergunta.length > 90 ? "…" : ""}</span>
        </span>
        <span className="quieto">{a ? (qtd === 0 ? "sem correções" : `${qtd} correção(ões)`) : "sem análise"}</span>
      </summary>
      <p className="quieto">Pergunta: {pergunta}</p>
      <p>{t.texto}</p>
      {t.duracao_s != null && (
        <p className="quieto pequeno">
          {fmt(t.palavras_por_minuto ?? 0)} palavras/min · {t.pausas_longas ?? 0} pausa(s) longa(s) · {fmt(t.fillers_por_minuto ?? 0, 1)}{" "}
          hesitações/min · {fmt(t.duracao_s)} s
        </p>
      )}
      {a && (
        <>
          {!a.respondeu_a_pergunta && <p className="aviso-linha">Não respondeu exatamente ao que foi perguntado.</p>}
          {a.erros.length > 0 && (
            <ul className="correcoes">
              {a.erros.map((e, i) => (
                <li key={i}>
                  <span className="errado">{e.trecho}</span> → <span className="certo">{e.correcao}</span>
                  <span className="quieto"> · {e.tipo}: {e.explicacao}</span>
                </li>
              ))}
            </ul>
          )}
          {a.pouco_natural.length > 0 && (
            <ul className="correcoes">
              {a.pouco_natural.map((e, i) => (
                <li key={i}>
                  <span className="quieto">Mais natural:</span> {e.trecho} → <span className="certo">{e.sugestao}</span>
                </li>
              ))}
            </ul>
          )}
          {a.lacunas_vocabulario.length > 0 && <p className="quieto">Vocabulário que faltou: {a.lacunas_vocabulario.join(", ")}</p>}
          <p className="quieto">{a.notas_conteudo}</p>
        </>
      )}
    </details>
  );
}

export function Relatorio({ id }: { id: number }) {
  const [s, setS] = useState<SessaoDetalhe | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [encerrando, setEncerrando] = useState(false);

  useEffect(() => {
    let vivo = true;
    const carregar = () =>
      api
        .sessao(id)
        .then((d) => vivo && setS(d))
        .catch((e) => vivo && setErro(mensagemDeErro(e)));
    carregar();
    // Os cartões de revisão são criados em segundo plano logo depois da avaliação.
    const t = window.setTimeout(carregar, 8000);
    return () => {
      vivo = false;
      window.clearTimeout(t);
    };
  }, [id]);

  const soEncerrar = async () => {
    setEncerrando(true);
    try {
      await api.cancelar(id);
      setS(await api.sessao(id));
    } catch (e) {
      setErro(mensagemDeErro(e));
    } finally {
      setEncerrando(false);
    }
  };

  const encerrar = async () => {
    setEncerrando(true);
    try {
      await api.encerrar(id);
      setS(await api.sessao(id));
    } catch (e) {
      setErro(mensagemDeErro(e));
    } finally {
      setEncerrando(false);
    }
  };

  if (erro && !s) return <div className="aviso-caixa erro">{erro}</div>;
  if (!s) return <p className="quieto">Carregando…</p>;

  const respostas: { t: TurnoOut; pergunta: string }[] = [];
  let ultimaPergunta = "";
  for (const t of s.turnos) {
    if (t.falante === "entrevistador") ultimaPergunta = t.texto;
    else respostas.push({ t, pergunta: ultimaPergunta });
  }
  const persona = NOME_PERSONA[s.persona ?? ""] ?? s.persona;

  return (
    <div className="relatorio">
      <div className="cabecalho">
        <div>
          <h1>
            {NOME_ETAPA[s.etapa ?? ""] ?? s.etapa} com {persona}
          </h1>
          <p className="quieto">
            {dataCurta(s.iniciada_em)} · sessão {s.id} · custo US$ {s.custo_usd.toFixed(3)}
          </p>
        </div>
        {s.veredito && (
          <div className={`veredito v-${s.veredito.toLowerCase().replace(/\s+/g, "-")}`}>
            {s.veredito}
            {s.nota_geral != null && <span> {fmt(s.nota_geral, 1)}</span>}
          </div>
        )}
      </div>

      {erro && <div className="aviso-caixa erro">{erro}</div>}

      {s.status === "ativa" && (
        <div className="aviso-caixa">
          Esta sessão ficou aberta.
          <div className="linha">
            <button className="primario" onClick={() => ir(`/sessao?retomar=${s.id}`)}>
              Continuar a entrevista
            </button>
            <button className="secundario" disabled={encerrando} onClick={encerrar}>
              {encerrando ? "Aguarde…" : "Encerrar e avaliar agora"}
            </button>
            <button className="secundario" disabled={encerrando} onClick={soEncerrar}>
              Só encerrar (sem avaliação, sem custo)
            </button>
          </div>
        </div>
      )}
      {s.status === "erro" && <div className="aviso-caixa">Esta sessão parou por um erro; a avaliação não foi gerada.</div>}
      {s.status === "cancelada" && (
        <div className="aviso-caixa">Encerrada sem avaliação: as respostas e as correções ficaram salvas, e a sessão não gerou cartões.</div>
      )}

      <div className="indicadores">
        {s.fluencia ? (
          <>
            <Indicador rotulo="Ritmo" valor={`${fmt(s.fluencia.palavras_por_minuto)} ppm`} nota="natural: 110 a 150" />
            <Indicador rotulo="Hesitações" valor={`${fmt(s.fluencia.fillers_por_minuto, 1)}/min`} nota="uh, um, like…" />
            <Indicador rotulo="Pausas longas" valor={String(s.fluencia.pausas_longas)} nota={`em ${fmt(s.fluencia.minutos_falados, 1)} min de fala`} />
          </>
        ) : (
          <Indicador rotulo="Fluência" valor="—" nota="respostas digitadas não têm métricas de fala" />
        )}
        {s.latencia?.primeiro_audio_ms && (
          <Indicador
            rotulo="Persona começa a falar"
            valor={`${fmt(s.latencia.primeiro_audio_ms.mediana / 1000, 1)} s`}
            nota={`mediana · ${Math.round((s.latencia.dentro_da_meta ?? 0) * 100)}% dentro de 3,5 s`}
          />
        )}
        <Indicador
          rotulo="Cartões de revisão"
          valor={String(s.cartoes_criados)}
          nota={s.cartoes_criados > 0 ? "erros que viraram revisão" : s.status === "encerrada" ? "criados em segundos" : ""}
        />
      </div>

      {s.latencia && (
        <p className="quieto pequeno">
          Onde vai o tempo (medianas, a partir do fim da sua resposta):{" "}
          {[
            s.latencia.stt_ms && `transcrição ${fmt(s.latencia.stt_ms.mediana / 1000, 1)} s`,
            s.tempos_llm_ms?.decidir && `decisão do próximo passo ${fmt(s.tempos_llm_ms.decidir / 1000, 1)} s`,
            s.latencia.primeiro_token_ms && `primeiro texto ${fmt(s.latencia.primeiro_token_ms.mediana / 1000, 1)} s`,
            s.latencia.primeiro_audio_ms && `primeira voz ${fmt(s.latencia.primeiro_audio_ms.mediana / 1000, 1)} s`,
          ]
            .filter(Boolean)
            .join(" · ")}
        </p>
      )}

      {s.avaliacao_md && (
        <section className="cartao">
          <Markdown texto={s.avaliacao_md} />
        </section>
      )}

      {respostas.length > 0 && (
        <section className="cartao">
          <h2>Resposta por resposta</h2>
          {respostas.map((r, i) => (
            <Resposta key={r.t.ordem} t={r.t} pergunta={r.pergunta} n={i + 1} />
          ))}
        </section>
      )}

      <div className="linha">
        {s.cartoes_criados > 0 && (
          <button className="primario" onClick={() => ir("/revisao")}>
            Revisar os erros
          </button>
        )}
        <button className="secundario" onClick={() => ir("/")}>
          Nova entrevista
        </button>
      </div>
    </div>
  );
}
