"""Esquema das fases 0 e 1 (até então criado por create_all)

Bancos que já existiam recebem esta revisão como carimbo, sem rodar nada (ver app/migrations.py).

Revisão: 0001
Anterior:
Criada em: 2026-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _agora() -> sa.Column:
    return sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "perfil",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(80), nullable=False),
        sa.Column("cargo_alvo", sa.String(120)),
        sa.Column("nivel_alvo", sa.String(40)),
        sa.Column("mercado_alvo", sa.String(200)),
        sa.Column("linguagem_live_coding", sa.String(60)),
        sa.Column("niveis_cefr", sa.JSON()),
        sa.Column("objetivos", sa.JSON()),
        sa.Column("correcao", sa.String(20), nullable=False),
        sa.Column("perfil_md", sa.Text(), nullable=False),
        sa.Column("fonte", sa.String(300)),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "processo",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(160), nullable=False, unique=True),
        sa.Column("empresa", sa.String(120)),
        sa.Column("cargo", sa.String(120)),
        sa.Column("nivel", sa.String(40)),
        sa.Column("jd", sa.Text()),
        sa.Column("rubrica", sa.JSON()),
        sa.Column("roteiro", sa.JSON()),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("processo_md", sa.Text()),
        _agora(),
    )
    op.create_table(
        "documento",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tipo", sa.String(30), nullable=False),
        sa.Column("titulo", sa.String(200), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("fonte", sa.String(300), nullable=False, unique=True),
        sa.Column("processo_id", sa.Integer(), sa.ForeignKey("processo.id")),
        _agora(),
    )
    op.create_table(
        "pergunta",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("etapa", sa.String(30), nullable=False),
        sa.Column("tema", sa.String(120), nullable=False),
        sa.Column("nivel", sa.String(40)),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("pontos", sa.JSON()),
        sa.Column("fonte", sa.String(200)),
    )
    op.create_table(
        "sessao",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("etapa", sa.String(30)),
        sa.Column("persona", sa.String(20)),
        sa.Column("processo_id", sa.Integer(), sa.ForeignKey("processo.id")),
        sa.Column("thread_id", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("modelo_persona", sa.String(60)),
        sa.Column("iniciada_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("encerrada_em", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "turno",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sessao_id", sa.Integer(), sa.ForeignKey("sessao.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ordem", sa.Integer(), nullable=False),
        sa.Column("falante", sa.String(20), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("audio_path", sa.String(300)),
        sa.Column("duracao_s", sa.Float()),
        sa.Column("palavras_por_minuto", sa.Float()),
        sa.Column("pausas_longas", sa.Integer()),
        sa.Column("fillers_por_minuto", sa.Float()),
        sa.Column("analise", sa.JSON()),
        _agora(),
    )
    op.create_index("ix_turno_sessao_id", "turno", ["sessao_id"])
    op.create_table(
        "avaliacao",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sessao_id", sa.Integer(), sa.ForeignKey("sessao.id", ondelete="CASCADE"), nullable=False,
                  unique=True),
        sa.Column("veredito", sa.String(40)),
        sa.Column("nota_geral", sa.Float()),
        sa.Column("nivel_demonstrado", sa.String(60)),
        sa.Column("notas", sa.JSON()),
        sa.Column("relatorio_md", sa.Text(), nullable=False),
        _agora(),
    )
    op.create_table(
        "erro",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tipo", sa.String(40), nullable=False),
        sa.Column("regra", sa.String(300), nullable=False),
        sa.Column("exemplo_errado", sa.Text(), nullable=False),
        sa.Column("exemplo_certo", sa.Text(), nullable=False),
        sa.Column("vezes", sa.Integer(), nullable=False),
        sa.Column("primeira", sa.Date(), nullable=False),
        sa.Column("ultima", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
    )
    op.create_table(
        "ocorrencia",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("erro_id", sa.Integer(), sa.ForeignKey("erro.id", ondelete="CASCADE"), nullable=False),
        sa.Column("turno_id", sa.Integer(), sa.ForeignKey("turno.id", ondelete="SET NULL")),
        sa.Column("trecho", sa.Text(), nullable=False),
    )
    op.create_index("ix_ocorrencia_erro_id", "ocorrencia", ["erro_id"])
    op.create_table(
        "cartao",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("codigo", sa.String(20), unique=True),
        sa.Column("tipo", sa.String(10), nullable=False),
        sa.Column("tema", sa.String(120), nullable=False),
        sa.Column("pergunta", sa.Text(), nullable=False),
        sa.Column("pontos", sa.JSON()),
        sa.Column("modelo", sa.Text()),
        sa.Column("fonte", sa.String(200)),
        sa.Column("criado", sa.Date(), nullable=False),
        sa.Column("caixa", sa.Integer(), nullable=False),
        sa.Column("proxima", sa.Date(), nullable=False),
        sa.Column("erros", sa.Integer(), nullable=False),
        sa.Column("suspenso", sa.Boolean(), nullable=False),
        sa.Column("erro_id", sa.Integer(), sa.ForeignKey("erro.id", ondelete="SET NULL")),
    )
    op.create_table(
        "revisao",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("cartao_id", sa.Integer(), sa.ForeignKey("cartao.id", ondelete="CASCADE"), nullable=False),
        sa.Column("data", sa.Date(), nullable=False),
        sa.Column("nota", sa.String(10), nullable=False),
        sa.Column("caixa_antes", sa.Integer(), nullable=False),
        sa.Column("proxima_antes", sa.Date(), nullable=False),
        sa.Column("caixa_depois", sa.Integer(), nullable=False),
    )
    op.create_index("ix_revisao_cartao_id", "revisao", ["cartao_id"])
    op.create_table(
        "latencia_turno",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sessao_id", sa.Integer(), sa.ForeignKey("sessao.id", ondelete="CASCADE"), nullable=False),
        _agora(),
        sa.Column("stt_ms", sa.Integer()),
        sa.Column("primeiro_token_ms", sa.Integer()),
        sa.Column("primeiro_audio_ms", sa.Integer()),
        sa.Column("total_ms", sa.Integer()),
        sa.Column("provedor_stt", sa.String(60)),
        sa.Column("provedor_tts", sa.String(60)),
    )
    op.create_index("ix_latencia_turno_sessao_id", "latencia_turno", ["sessao_id"])
    op.create_table(
        "uso",
        sa.Column("id", sa.Integer(), primary_key=True),
        _agora(),
        sa.Column("operacao", sa.String(10), nullable=False),
        sa.Column("provedor", sa.String(60), nullable=False),
        sa.Column("modelo", sa.String(60)),
        sa.Column("papel", sa.String(30)),
        sa.Column("quantidade", sa.Float(), nullable=False),
        sa.Column("unidade", sa.String(12), nullable=False),
        sa.Column("custo_usd", sa.Float(), nullable=False),
        sa.Column("sessao_id", sa.Integer(), sa.ForeignKey("sessao.id", ondelete="SET NULL")),
        sa.Column("detalhes", sa.JSON()),
    )
    op.create_index("ix_uso_criado_em", "uso", ["criado_em"])
    op.create_index("ix_uso_sessao_id", "uso", ["sessao_id"])


def downgrade() -> None:
    for tabela in ("uso", "latencia_turno", "revisao", "cartao", "ocorrencia", "erro", "avaliacao", "turno", "sessao",
                   "pergunta", "documento", "processo", "perfil"):
        op.drop_table(tabela)
