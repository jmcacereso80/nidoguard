"""whatsapp con tecnicos: numero publicado en su sitio, canal de cada llamada y mensajes

Revision ID: 0020
Revises: 0019
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0020'
down_revision = '0019'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('service_providers', sa.Column('whatsapp_e164', sa.String(20)))
    op.add_column('service_providers', sa.Column('whatsapp_source_url', sa.String(500)))
    op.add_column('service_providers', sa.Column('whatsapp_checked_at', sa.DateTime(timezone=True)))
    op.create_index('ix_service_providers_whatsapp_e164', 'service_providers', ['whatsapp_e164'])
    op.add_column('service_calls', sa.Column('channel', sa.String(10), nullable=False, server_default='telefono'))
    op.add_column('service_calls', sa.Column('reply_by', sa.DateTime(timezone=True)))
    op.create_table(
        'whatsapp_messages',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('direction', sa.String(3), nullable=False),
        sa.Column('phone_e164', sa.String(20), nullable=False, index=True),
        sa.Column('provider_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('service_providers.id', ondelete='SET NULL')),
        sa.Column('call_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('service_calls.id', ondelete='SET NULL'), index=True),
        sa.Column('kind', sa.String(14), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('status', sa.String(10), nullable=False, index=True),
        sa.Column('reason', sa.String(200)),
        sa.Column('cold', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('external_id', sa.String(120), unique=True),
        sa.Column('attempts', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('not_before', sa.DateTime(timezone=True)),
        sa.Column('sent_at', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table('whatsapp_messages')
    op.drop_column('service_calls', 'reply_by')
    op.drop_column('service_calls', 'channel')
    op.drop_index('ix_service_providers_whatsapp_e164', table_name='service_providers')
    op.drop_column('service_providers', 'whatsapp_checked_at')
    op.drop_column('service_providers', 'whatsapp_source_url')
    op.drop_column('service_providers', 'whatsapp_e164')
