from datetime import date

from app.importer.parse import parse_baralho, parse_perfil, parse_processo, scan, split_frontmatter
from app.interview.report import parse_header

PERFIL = """---
nome: Guilherme
cargo_alvo_padrao: Backend Engineer (Java)
nivel_alvo_padrao: Sênior
mercado_alvo: exterior, remoto
---

# Perfil

## Resumo
Texto.
"""


def test_frontmatter_e_perfil():
    meta, corpo = split_frontmatter(PERFIL)
    assert meta["nome"] == "Guilherme"
    assert corpo.lstrip().startswith("# Perfil")
    p = parse_perfil(PERFIL)
    assert (p.nome, p.cargo_alvo, p.nivel_alvo) == ("Guilherme", "Backend Engineer (Java)", "Sênior")
    assert p.perfil_md == PERFIL and p.linguagem_live_coding is None


def test_sem_frontmatter():
    assert split_frontmatter("# Só texto") == ({}, "# Só texto")
    assert parse_perfil("# Só texto").nome == "Candidato"


def test_baralho_preserva_agenda_e_historico():
    raw = {"versao": 1, "cartoes": [
        {"id": "c0001", "tema": "LLM", "pergunta": "What is a token?", "pontos": ["*unit of text"], "modelo": "...",
         "fonte": "x", "criado": "2026-11-28", "caixa": 3, "proxima": "2026-12-10", "erros": 1,
         "historico": [{"data": "2026-11-28", "nota": "errei", "caixa_antes": 1, "proxima_antes": "2026-11-28"},
                       {"data": "2026-11-29", "nota": "facil", "caixa_antes": 1, "proxima_antes": "2026-11-29"}]},
        {"id": "c0002", "pergunta": ""},
    ]}
    cartoes = parse_baralho(raw)
    assert len(cartoes) == 1
    c = cartoes[0]
    assert (c.codigo, c.caixa, c.proxima, c.erros) == ("c0001", 3, date(2026, 12, 10), 1)
    assert [r.nota for r in c.revisoes] == ["errei", "facil"]


def test_processo():
    p = parse_processo("ambev-java-senior", "---\nempresa: AMBEV\ncargo: Desenvolvedor Java\nnivel: Sênior\n---\nJD")
    assert (p.empresa, p.nivel, p.status) == ("AMBEV", "Sênior", "ativo")


def test_scan(tmp_path):
    (tmp_path / "perfil").mkdir()
    (tmp_path / "perfil" / "perfil.md").write_text(PERFIL, encoding="utf-8")
    (tmp_path / "processos" / "x").mkdir(parents=True)
    (tmp_path / "processos" / "x" / "processo.md").write_text("---\nempresa: X\n---\n", encoding="utf-8")
    o = scan(tmp_path)
    assert o.perfil is not None and o.baralho is None and len(o.processos) == 1 and o.curriculos == []


def test_cabecalho_do_relatorio():
    md = ("# Avaliação — RH · Treino default · 2026-12-09\n\n**Veredito:** Aprovado com ressalvas — para Backend "
          "Sênior\n**Nível demonstrado:** Pleno +. Bons exemplos.\n**Nota geral:** 3,2 / 5 (média) · Dicas: 0\n")
    h = parse_header(md)
    assert (h.veredito, h.nota_geral, h.nivel_demonstrado) == ("Aprovado com ressalvas", 3.2, "Pleno +")
    assert parse_header("sem cabeçalho") == type(h)(None, None, None)
