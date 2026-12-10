"""Importa perfil, currículos, processos e flashcards do bot-interviewer. Pode rodar de novo: atualiza em vez de duplicar.

Uso: docker compose run --rm api python -m app.importer.run [--origem /dados/bot-interviewer]
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete, select

from app import db
from app.config import get_settings
from app.importer.parse import parse_baralho, parse_perfil, parse_processo, scan
from app.models import Cartao, Documento, Perfil, Processo, Revisao


async def importar(origem: Path) -> dict[str, int]:
    s = get_settings()
    sm = db.init_engine(s.database_url)
    await db.create_schema(s.database_url)
    o = scan(origem)
    contagem = {"perfil": 0, "documentos": 0, "processos": 0, "cartoes": 0, "revisoes": 0}
    async with sm() as session:
        if o.perfil:
            p = parse_perfil(o.perfil.read_text(encoding="utf-8"))
            atual = await session.scalar(select(Perfil).order_by(Perfil.id).limit(1)) or Perfil()
            atual.nome, atual.cargo_alvo, atual.nivel_alvo = p.nome, p.cargo_alvo, p.nivel_alvo
            atual.mercado_alvo, atual.linguagem_live_coding = p.mercado_alvo, p.linguagem_live_coding
            atual.fonte, atual.perfil_md = p.fonte, p.perfil_md
            atual.atualizado_em = datetime.now(UTC)
            session.add(atual)
            contagem["perfil"] = 1

        for caminho in o.curriculos:
            fonte = str(caminho.relative_to(origem))
            doc = await session.scalar(select(Documento).where(Documento.fonte == fonte)) or Documento(fonte=fonte)
            doc.tipo, doc.titulo, doc.texto = "curriculo", caminho.name, caminho.read_text(encoding="utf-8")
            session.add(doc)
            contagem["documentos"] += 1

        for caminho in o.processos:
            pi = parse_processo(caminho.parent.name, caminho.read_text(encoding="utf-8"))
            proc = await session.scalar(select(Processo).where(Processo.slug == pi.slug)) or Processo(slug=pi.slug)
            proc.empresa, proc.cargo, proc.nivel = pi.empresa, pi.cargo, pi.nivel
            proc.status, proc.processo_md, proc.jd = pi.status, pi.processo_md, pi.processo_md
            session.add(proc)
            contagem["processos"] += 1

        if o.baralho:
            for ci in parse_baralho(o.baralho.read_text(encoding="utf-8")):
                c = await session.scalar(select(Cartao).where(Cartao.codigo == ci.codigo))
                if c is None:
                    c = Cartao(codigo=ci.codigo, tipo="qa")
                    session.add(c)
                else:
                    await session.execute(delete(Revisao).where(Revisao.cartao_id == c.id))
                c.tema, c.pergunta, c.pontos, c.modelo, c.fonte = ci.tema, ci.pergunta, ci.pontos, ci.modelo, ci.fonte
                c.criado, c.caixa, c.proxima, c.erros, c.suspenso = ci.criado, ci.caixa, ci.proxima, ci.erros, ci.suspenso
                await session.flush()
                for i, r in enumerate(ci.revisoes):
                    depois = ci.revisoes[i + 1].caixa_antes if i + 1 < len(ci.revisoes) else ci.caixa
                    session.add(Revisao(cartao_id=c.id, data=r.data, nota=r.nota, caixa_antes=r.caixa_antes,
                                        proxima_antes=r.proxima_antes, caixa_depois=depois))
                    contagem["revisoes"] += 1
                contagem["cartoes"] += 1
        await session.commit()
    await db.dispose()
    return contagem


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--origem", default="/dados/bot-interviewer", help="pasta do bot-interviewer")
    a = ap.parse_args()
    origem = Path(a.origem)
    if not origem.is_dir():
        raise SystemExit(f"Pasta não encontrada: {origem}. Confira BOT_INTERVIEWER_DIR no .env.")
    c = asyncio.run(importar(origem))
    print(f"Importado: {c['perfil']} perfil, {c['documentos']} documentos, {c['processos']} processos, "
          f"{c['cartoes']} cartões com {c['revisoes']} revisões.")


if __name__ == "__main__":
    main()
