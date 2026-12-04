"""pase de visita: PIN de 6 digitos que el tecnico escribe para iniciar el trabajo

Revision ID: 0026
Revises: 0025
"""
from alembic import op
import sqlalchemy as sa

revision = '0026'
down_revision = '0025'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('visit_passes', sa.Column('pin', sa.String(6)))
    op.add_column('visit_passes', sa.Column('pin_ok', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.add_column('visit_passes', sa.Column('pin_attempts', sa.Integer(), nullable=False, server_default=sa.text('0')))


def downgrade() -> None:
    for c in ('pin_attempts', 'pin_ok', 'pin'):
        op.drop_column('visit_passes', c)
