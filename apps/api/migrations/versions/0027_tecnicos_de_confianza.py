"""tecnicos de confianza: la persona agrega a sus propios tecnicos y les pide cotizacion directo

Revision ID: 0027
Revises: 0026
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = '0027'
down_revision = '0026'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'trusted_providers',
        sa.Column('id', pg.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('organization_id', pg.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('provider_id', pg.UUID(as_uuid=True), sa.ForeignKey('service_providers.id'), nullable=False),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('phone_e164', sa.String(20), nullable=False),
        sa.Column('is_whatsapp', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('asset_ids', pg.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('organization_id', 'phone_e164', name='uq_trusted_org_phone'),
    )
    op.create_index('ix_trusted_providers_organization_id', 'trusted_providers', ['organization_id'])
    op.add_column('service_requests', sa.Column('trusted_provider_id', pg.UUID(as_uuid=True)))


def downgrade() -> None:
    op.drop_column('service_requests', 'trusted_provider_id')
    op.drop_index('ix_trusted_providers_organization_id', table_name='trusted_providers')
    op.drop_table('trusted_providers')
