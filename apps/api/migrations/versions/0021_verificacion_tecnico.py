"""verificacion de identidad del tecnico (Didit): sello en el tecnico y una fila por verificacion

Revision ID: 0021
Revises: 0020
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0021'
down_revision = '0020'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('service_providers', sa.Column('verified_at', sa.DateTime(timezone=True)))
    op.add_column('service_providers', sa.Column('verified_until', sa.DateTime(timezone=True)))
    op.add_column('service_providers', sa.Column('verified_first_name', sa.String(60)))
    op.create_table(
        'provider_verifications',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('provider_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('service_providers.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('appointment_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('service_appointments.id', ondelete='SET NULL'), index=True),
        sa.Column('state', sa.String(18), nullable=False, server_default='esperando_contacto'),
        sa.Column('channel', sa.String(10)),
        sa.Column('contact_e164', sa.String(20)),
        sa.Column('contact_source', sa.String(10)),
        sa.Column('contact_at', sa.DateTime(timezone=True)),
        sa.Column('session_id', sa.String(80), index=True),
        sa.Column('link', sa.String(500)),
        sa.Column('last_event_id', sa.String(80)),
        sa.Column('sent_at', sa.DateTime(timezone=True)),
        sa.Column('decided_at', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table('provider_verifications')
    op.drop_column('service_providers', 'verified_first_name')
    op.drop_column('service_providers', 'verified_until')
    op.drop_column('service_providers', 'verified_at')
