"""pase de visita: verificacion de llegada (cercania al domicilio y selfie con Didit)

Revision ID: 0025
Revises: 0024
"""
from alembic import op
import sqlalchemy as sa

revision = '0025'
down_revision = '0024'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('visit_passes', sa.Column('near_ok', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.add_column('visit_passes', sa.Column('near_checked_at', sa.DateTime(timezone=True)))
    op.add_column('visit_passes', sa.Column('near_distance_m', sa.Float()))
    op.add_column('visit_passes', sa.Column('face_state', sa.String(12)))
    op.add_column('visit_passes', sa.Column('face_mode', sa.String(6)))
    op.add_column('visit_passes', sa.Column('face_session_id', sa.String(100)))
    op.add_column('visit_passes', sa.Column('face_link', sa.String(500)))
    op.add_column('visit_passes', sa.Column('face_at', sa.DateTime(timezone=True)))
    op.add_column('visit_passes', sa.Column('face_attempts', sa.Integer(), nullable=False, server_default=sa.text('0')))
    op.create_index('ix_visit_passes_face_session_id', 'visit_passes', ['face_session_id'])


def downgrade() -> None:
    op.drop_index('ix_visit_passes_face_session_id', table_name='visit_passes')
    for c in ('face_attempts', 'face_at', 'face_link', 'face_session_id', 'face_mode', 'face_state', 'near_distance_m', 'near_checked_at', 'near_ok'):
        op.drop_column('visit_passes', c)
