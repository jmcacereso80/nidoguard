"""Creditos en mitades (1 credito = 2 piezas) y canal del destino del encargo.

Los lotes, los movimientos y el cobro de encargos pasan a piezas: lo que ya existia se multiplica por 2 y la persona lo sigue viendo igual
(3 creditos = 6 piezas = "3 creditos"). El encargo guarda de una vez por donde se le habla al negocio (whatsapp o llamada).

Revision ID: 0032
Revises: 0031
"""
import sqlalchemy as sa
from alembic import op

revision = '0032'
down_revision = '0031'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE credit_lots SET amount = amount * 2, remaining = remaining * 2")
    op.execute("UPDATE credit_movements SET delta = delta * 2")
    op.execute("UPDATE encargos SET creditos = creditos * 2")
    op.add_column("encargos", sa.Column("destino_canal", sa.String(length=10), nullable=True))
    op.add_column("credit_movements", sa.Column("encargo_id", sa.UUID(), sa.ForeignKey("encargos.id", ondelete="SET NULL"), nullable=True))
    op.create_index("ix_credit_movements_encargo_id", "credit_movements", ["encargo_id"])
    # Lo que ya existe: el canal del contacto; sin contacto, llamada si WhatsApp ya dijo que ese numero no lo tiene, y si no, WhatsApp.
    op.execute("UPDATE encargos e SET destino_canal = c.canal FROM contactos c WHERE e.contacto_id = c.id")
    op.execute("""UPDATE encargos e SET destino_canal = 'llamada' WHERE e.destino_canal IS NULL AND e.destino_telefono IS NOT NULL AND EXISTS
                  (SELECT 1 FROM whatsapp_messages m WHERE m.phone_e164 = e.destino_telefono AND m.status = 'omitido' AND m.reason = 'el numero no tiene WhatsApp')""")
    op.execute("UPDATE encargos SET destino_canal = 'whatsapp' WHERE destino_canal IS NULL AND destino_telefono IS NOT NULL")


def downgrade() -> None:
    op.drop_index("ix_credit_movements_encargo_id", table_name="credit_movements")
    op.drop_column("credit_movements", "encargo_id")
    op.drop_column("encargos", "destino_canal")
    op.execute("UPDATE encargos SET creditos = creditos / 2")
    op.execute("UPDATE credit_movements SET delta = delta / 2")
    op.execute("UPDATE credit_lots SET amount = amount / 2, remaining = remaining / 2")
