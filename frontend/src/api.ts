// Chamadas REST da API (mesma origem). Erros viram ApiError com a mensagem do backend em português.

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function req<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  const r = await fetch(caminho, {
    method: metodo,
    headers: corpo === undefined ? undefined : { "Content-Type": "application/json" },
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  });
  const texto = await r.text();
  const dados = texto ? JSON.parse(texto) : null;
  if (!r.ok) {
    const detalhe = dados && typeof dados.detail === "string" ? dados.detail : `Erro ${r.status}`;
    throw new ApiError(r.status, detalhe);
  }
  return dados as T;
}

export type Etapa = "rh" | "tecnica" | "final";
export type Nota = "errei" | "parcial" | "bom" | "facil";

export interface Saude {
  banco: string;
  chaves_llm: { openai: boolean; anthropic: boolean };
  stt: { escolhido: string; disponiveis: string[] };
  tts: { escolhido: string; disponiveis: string[] };
  modelos: Record<string, { modelo: string; provedor: string }>;
}

export interface ProvedorVoz {
  provedor: string;
  nome: string;
  ok: boolean;
  detalhe: string;
}

export interface TesteVoz {
  tts: ProvedorVoz[];
  stt: ProvedorVoz[];
  tts_ok: boolean;
  stt_ok: boolean;
}

export interface UsoMes {
  gasto_usd: number;
  limite_usd: number;
  restante_usd: number;
  nivel: "ok" | "aviso" | "bloqueado";
  por_operacao: Record<string, number>;
}

export interface Perfil {
  nome: string;
  cargo_alvo: string | null;
  nivel_alvo: string | null;
}

export interface SessaoResumo {
  id: number;
  tipo: string;
  etapa: string | null;
  persona: string | null;
  status: string;
  iniciada_em: string;
  encerrada_em: string | null;
  veredito: string | null;
  nota_geral: number | null;
}

export interface ErroIngles {
  trecho: string;
  correcao: string;
  tipo: string;
  explicacao: string;
}

export interface Analise {
  erros: ErroIngles[];
  pouco_natural: { trecho: string; sugestao: string }[];
  lacunas_vocabulario: string[];
  respondeu_a_pergunta: boolean;
  notas_conteudo: string;
}

export interface TurnoOut {
  ordem: number;
  falante: "entrevistador" | "candidato";
  texto: string;
  analise: Analise | null;
  duracao_s: number | null;
  palavras_por_minuto: number | null;
  pausas_longas: number | null;
  fillers_por_minuto: number | null;
}

export interface Fluencia {
  respostas_faladas: number;
  minutos_falados: number;
  palavras_por_minuto: number;
  fillers_por_minuto: number;
  pausas_longas: number;
}

export interface Estatistica {
  mediana: number;
  p90: number;
}

export interface Latencia {
  turnos: number;
  meta_ms: number;
  stt_ms: Estatistica | null;
  primeiro_token_ms: Estatistica | null;
  primeiro_audio_ms: Estatistica | null;
  total_ms: Estatistica | null;
  dentro_da_meta: number | null;
}

export interface SessaoDetalhe extends SessaoResumo {
  turnos: TurnoOut[];
  avaliacao_md: string | null;
  fluencia: Fluencia | null;
  latencia: Latencia | null;
  cartoes_criados: number;
  custo_usd: number;
  tempos_llm_ms?: Record<string, number> | null;
}

export interface CartaoFila {
  id: number;
  tipo: "qa" | "ingles";
  tema: string;
  caixa: number;
  proxima: string;
  erros: number;
}

export interface Exercicio {
  cartao_id: number;
  tipo: "qa" | "ingles";
  tema: string;
  enunciado: string;
  variante: boolean;
  esperado: string | null;
  caixa: number;
  dificil: boolean;
}

export interface ResultadoRevisao {
  cartao_id: number;
  nota: Nota;
  caixa: number;
  proxima: string;
  dificil: boolean;
  intervalo_dias: number;
  resposta_modelo: string | null;
  certo?: string;
  faltou?: string;
  errado?: string;
  resposta_ideal?: string;
}

export interface ErroFrequente {
  id: number;
  tipo: string;
  regra: string;
  vezes: number;
  exemplo_errado: string;
  exemplo_certo: string;
  status: string;
}

export interface ResumoRevisao {
  na_fila_hoje: number;
  vencidos: number;
  nunca_estudados: number;
  revisados_hoje: number;
  total: { qa: number; ingles: number };
  erros_frequentes: ErroFrequente[];
}

export interface ErroEsperado {
  trecho: string;
  correcao: string;
  tipo: string;
  explicacao: string;
}

export interface GoldenItem {
  id: number;
  chave: string;
  origem: "sessao" | "sintetico";
  pergunta: string;
  resposta: string;
  erros_esperados: ErroEsperado[];
  status: "pendente" | "revisado" | "descartado";
  observacao: string | null;
}

export const TIPOS_DE_ERRO = [
  "Tempo verbal",
  "Preposição",
  "Artigo",
  "Concordância",
  "Ordem das palavras",
  "Pergunta/auxiliar",
  "Collocation",
  "Falso cognato",
  "Vocabulário",
  "Outro",
];

export const api = {
  saude: () => req<Saude>("GET", "/api/saude"),
  uso: () => req<UsoMes>("GET", "/api/uso/mes"),
  perfil: () => req<Perfil>("GET", "/api/perfil"),
  sessoes: () => req<SessaoResumo[]>("GET", "/api/sessoes"),
  sessao: (id: number) => req<SessaoDetalhe>("GET", `/api/sessoes/${id}`),
  encerrar: (id: number) => req<{ avaliacao_md: string | null }>("POST", `/api/sessoes/${id}/encerrar`),
  cancelar: (id: number) => req<{ sessao_id: number; status: string }>("POST", `/api/sessoes/${id}/cancelar`),
  vozTeste: (forcar = false) => req<TesteVoz>("GET", `/api/voz/teste${forcar ? "?forcar=true" : ""}`),
  fila: () => req<CartaoFila[]>("GET", "/api/revisao/fila"),
  resumoRevisao: () => req<ResumoRevisao>("GET", "/api/revisao/resumo"),
  exercicio: (id: number) => req<Exercicio>("GET", `/api/revisao/cartoes/${id}/exercicio`),
  responder: (
    id: number,
    corpo: { resposta?: string; nota?: Nota; enunciado?: string; esperado?: string | null },
  ) => req<ResultadoRevisao>("POST", `/api/revisao/cartoes/${id}/resposta`, corpo),
  desfazer: (id: number) => req<{ caixa: number }>("POST", `/api/revisao/cartoes/${id}/desfazer`),
  golden: () => req<GoldenItem[]>("GET", "/api/golden"),
  atualizarGolden: (id: number, corpo: { erros_esperados?: ErroEsperado[]; status?: GoldenItem["status"]; observacao?: string }) =>
    req<GoldenItem>("PUT", `/api/golden/${id}`, corpo),
  importarGolden: () => req<{ novos: number; atualizados: number; mantidos: number; avisos: string[] }>("POST", "/api/golden/importar"),
};

export const NOME_ETAPA: Record<string, string> = { rh: "RH", tecnica: "Técnica", final: "Final" };
export const NOME_STATUS: Record<string, string> = {
  ativa: "aberta",
  encerrada: "avaliada",
  cancelada: "sem avaliação",
  erro: "parou com erro",
};
export const NOME_PERSONA: Record<string, string> = { emma: "Emma", david: "David", sarah: "Sarah" };

export function dataCurta(iso: string): string {
  return new Date(iso).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}

export function mensagemDeErro(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}
