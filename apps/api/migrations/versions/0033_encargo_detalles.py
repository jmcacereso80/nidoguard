"""Lo que la persona respondio antes de pedir (personas, horarios, etc.), para no preguntarselo despues.

Revision ID: 0033
Revises: 0032
"""
import sqlalchemy as sa
from alembic import op

revision = '0033'
down_revision = '0032'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("encargos", sa.Column("detalles", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("encargos", "detalles")
