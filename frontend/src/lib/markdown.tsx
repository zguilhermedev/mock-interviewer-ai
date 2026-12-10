import { marked } from "marked";

// O relatório vem do nosso LLM; mesmo assim, HTML cru não é renderizado (o "<" vira texto).
export function Markdown({ texto }: { texto: string }) {
  const html = marked.parse(texto.replace(/</g, "&lt;"), { async: false, gfm: true, breaks: false }) as string;
  return <div className="md" dangerouslySetInnerHTML={{ __html: html }} />;
}
