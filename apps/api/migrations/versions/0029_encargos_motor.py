"""Encargos: conversacion, canal, intentos y llamada para que Porfa los ejecute sola.

Revision ID: 0029
Revises: 0028
"""
import sqlalchemy as sa
from alembic import op

revision = '0029'
down_revision = '0028'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("encargos", sa.Column("charla", sa.Text(), nullable=True))
    op.add_column("encargos", sa.Column("sin_leer", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("encargos", sa.Column("canal", sa.String(10), nullable=True))
    op.add_column("encargos", sa.Column("intentos", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("encargos", sa.Column("contactado_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("encargos", sa.Column("retell_call_id", sa.String(80), nullable=True))
    op.create_index("ix_encargos_retell_call_id", "encargos", ["retell_call_id"])


def downgrade() -> None:
    op.drop_index("ix_encargos_retell_call_id", table_name="encargos")
    for c in ("retell_call_id", "contactado_at", "intentos", "canal", "sin_leer", "charla"):
        op.drop_column("encargos", c)
