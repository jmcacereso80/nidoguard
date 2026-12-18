"""Dato que un negocio pidio y Porfa no tiene: se le pregunta a la persona.

Revision ID: 0031
Revises: 0030
"""
import sqlalchemy as sa
from alembic import op

revision = '0031'
down_revision = '0030'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("encargos", sa.Column("dato_pendiente", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("encargos", "dato_pendiente")
