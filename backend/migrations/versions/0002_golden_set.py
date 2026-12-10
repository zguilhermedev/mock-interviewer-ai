"""Golden set: respostas com os erros de inglês esperados, para os evals

Revisão: 0002
Anterior: 0001
Criada em: 2026-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "golden_item",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("chave", sa.String(40), nullable=False, unique=True),
        sa.Column("origem", sa.String(20), nullable=False),
        sa.Column("turno_id", sa.Integer(), sa.ForeignKey("turno.id", ondelete="SET NULL")),
        sa.Column("pergunta", sa.Text(), nullable=False),
        sa.Column("resposta", sa.Text(), nullable=False),
        sa.Column("erros_esperados", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("observacao", sa.Text()),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("golden_item")
