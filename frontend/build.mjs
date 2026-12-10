// Build do app: um bundle só (esbuild), sem servidor de desenvolvimento. Saída em dist/, servida pelo FastAPI.
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import * as esbuild from "esbuild";

await rm("dist", { recursive: true, force: true });
await mkdir("dist/assets", { recursive: true });

await esbuild.build({
  entryPoints: ["src/main.tsx"],
  bundle: true,
  minify: true,
  sourcemap: true,
  format: "esm",
  target: ["es2022"],
  jsx: "automatic",
  outfile: "dist/assets/app.js",
  define: { "process.env.NODE_ENV": '"production"' },
  logLevel: "info",
});

// Versão na URL dos assets: o navegador não fica com o bundle antigo depois de um build novo.
const html = await readFile("index.html", "utf8");
await writeFile("dist/index.html", html.replaceAll("__VERSAO__", Date.now().toString(36)));
