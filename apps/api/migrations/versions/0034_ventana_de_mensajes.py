"""Horario de contacto segun el negocio: cada mensaje de WhatsApp guarda su ventana (comercial o comida).

Revision ID: 0034
Revises: 0033
"""
import sqlalchemy as sa
from alembic import op

revision = '0034'
down_revision = '0033'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("whatsapp_messages", sa.Column("ventana", sa.String(12), nullable=False, server_default="comercial"))


def downgrade() -> None:
    op.drop_column("whatsapp_messages", "ventana")
