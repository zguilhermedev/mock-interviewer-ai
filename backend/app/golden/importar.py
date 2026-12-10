"""Importa itens do golden set a partir de arquivos JSON. Pode rodar de novo: o que você já revisou não muda.

Uso: docker compose exec api python -m app.golden.importar [arquivos...]
Sem argumentos: evals/golden_sintetico.json (no git) e data/golden/respostas_reais.json (só no seu PC).

Formato de cada item:
  sintético: {"chave", "origem": "sintetico", "pergunta", "resposta", "erros_esperados": [...]}
  da sessão: {"chave", "origem": "sessao", "sessao_id", "ordem", "erros_esperados": [...]}
             (pergunta e resposta saem do banco, pelo turno daquela sessão)
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import GoldenItem, Turno


def arquivos_padrao(repo_root: Path, data_dir: Path) -> list[Path]:
    return [p for p in (repo_root / "evals" / "golden_sintetico.json", data_dir / "golden" / "respostas_reais.json")
            if p.is_file()]


async def _do_turno(db: AsyncSession, sessao_id: int, ordem: int) -> tuple[Turno | None, str]:
    turno = await db.scalar(select(Turno).where(Turno.sessao_id == sessao_id, Turno.ordem == ordem,
                                                Turno.falante == "candidato"))
    pergunta = await db.scalar(
        select(Turno.texto).where(Turno.sessao_id == sessao_id, Turno.ordem < ordem, Turno.falante == "entrevistador")
        .order_by(Turno.ordem.desc()).limit(1))
    return turno, pergunta or ""


async def importar_itens(sm: async_sessionmaker[AsyncSession], arquivos: list[Path]) -> dict[str, Any]:
    novos = atualizados = mantidos = 0
    avisos: list[str] = []
    async with sm() as db:
        for arquivo in arquivos:
            for it in json.loads(arquivo.read_text(encoding="utf-8")):
                chave, turno_id = str(it["chave"]), None
                pergunta, resposta = str(it.get("pergunta", "")), str(it.get("resposta", ""))
                if it.get("origem") == "sessao":
                    turno, pergunta = await _do_turno(db, int(it["sessao_id"]), int(it["ordem"]))
                    if turno is None:
                        avisos.append(f"{chave}: turno não encontrado no banco")
                        continue
                    turno_id, resposta = turno.id, turno.texto
                erros = list(it.get("erros_esperados", []))
                for e in erros:
                    if str(e.get("trecho", "")).lower() not in resposta.lower():
                        avisos.append(f"{chave}: trecho fora da resposta: {e.get('trecho')!r}")
                item = await db.scalar(select(GoldenItem).where(GoldenItem.chave == chave))
                if item is None:
                    db.add(GoldenItem(chave=chave, origem=str(it.get("origem", "sintetico")), turno_id=turno_id,
                                      pergunta=pergunta, resposta=resposta, erros_esperados=erros, status="pendente"))
                    novos += 1
                elif item.status == "pendente":
                    item.pergunta, item.resposta, item.erros_esperados, item.turno_id = pergunta, resposta, erros, turno_id
                    atualizados += 1
                else:
                    mantidos += 1  # já revisado ou descartado: a sua revisão vale
        await db.commit()
    return {"novos": novos, "atualizados": atualizados, "mantidos": mantidos, "avisos": avisos,
            "arquivos": [str(a) for a in arquivos]}


async def _main(arquivos: list[Path]) -> None:
    from app import db
    from app.config import REPO_ROOT, get_settings

    s = get_settings()
    sm = db.init_engine(s.database_url)
    await db.create_schema(s.database_url)
    try:
        r = await importar_itens(sm, arquivos or arquivos_padrao(REPO_ROOT, s.data_dir))
    finally:
        await db.dispose()
    print(f"Golden set: {r['novos']} novos, {r['atualizados']} atualizados, {r['mantidos']} mantidos (já revisados)")
    for a in r["avisos"]:
        print(f"  aviso: {a}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arquivos", nargs="*", type=Path)
    asyncio.run(_main(ap.parse_args().arquivos))
