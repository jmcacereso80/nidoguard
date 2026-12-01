"""planes, suscripciones, compras y creditos (Stripe)

Revision ID: 0022
Revises: 0021
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0022'
down_revision = '0021'
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)
PK = dict(primary_key=True, server_default=sa.text('gen_random_uuid()'))
NOW = dict(nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    op.add_column('organizations', sa.Column('stripe_customer_id', sa.String(64), unique=True))
    op.create_table(
        'subscriptions',
        sa.Column('id', UUID, **PK),
        sa.Column('organization_id', UUID, sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('plan', sa.String(12), nullable=False),
        sa.Column('interval', sa.String(5), nullable=False),
        sa.Column('status', sa.String(14), nullable=False, server_default='activa'),
        sa.Column('stripe_subscription_id', sa.String(64), unique=True),
        sa.Column('price_lookup_key', sa.String(60)),
        sa.Column('current_period_start', sa.DateTime(timezone=True)),
        sa.Column('current_period_end', sa.DateTime(timezone=True)),
        sa.Column('cancel_at_period_end', sa.Boolean, nullable=False, server_default=sa.text('false')),
        sa.Column('invoices_paid', sa.Integer, nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), **NOW),
        sa.Column('updated_at', sa.DateTime(timezone=True), **NOW),
    )
    op.create_table(
        'purchases',
        sa.Column('id', UUID, **PK),
        sa.Column('organization_id', UUID, sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('created_by', UUID, sa.ForeignKey('users.id')),
        sa.Column('kind', sa.String(10), nullable=False),
        sa.Column('status', sa.String(10), nullable=False, server_default='pendiente', index=True),
        sa.Column('method', sa.String(6)),
        sa.Column('quantity', sa.Integer),
        sa.Column('price_lookup_key', sa.String(60)),
        sa.Column('amount_cents', sa.Integer),
        sa.Column('currency', sa.String(3), nullable=False, server_default='mxn'),
        sa.Column('stripe_session_id', sa.String(100), unique=True),
        sa.Column('stripe_payment_intent', sa.String(100), index=True),
        sa.Column('stripe_invoice_id', sa.String(100), unique=True),
        sa.Column('voucher_url', sa.String(500)),
        sa.Column('expires_at', sa.DateTime(timezone=True)),
        sa.Column('paid_at', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), **NOW),
    )
    op.create_table(
        'credit_lots',
        sa.Column('id', UUID, **PK),
        sa.Column('organization_id', UUID, sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('source', sa.String(8), nullable=False),
        sa.Column('amount', sa.Integer, nullable=False),
        sa.Column('remaining', sa.Integer, nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('purchase_id', UUID, sa.ForeignKey('purchases.id', ondelete='SET NULL'), unique=True),
        sa.Column('subscription_id', UUID, sa.ForeignKey('subscriptions.id', ondelete='SET NULL')),
        sa.Column('note', sa.String(200)),
        sa.Column('created_at', sa.DateTime(timezone=True), **NOW),
    )
    op.create_table(
        'credit_movements',
        sa.Column('id', UUID, **PK),
        sa.Column('organization_id', UUID, sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('lot_id', UUID, sa.ForeignKey('credit_lots.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('request_id', UUID, sa.ForeignKey('service_requests.id', ondelete='SET NULL'), index=True),
        sa.Column('kind', sa.String(12), nullable=False),
        sa.Column('delta', sa.Integer, nullable=False),
        sa.Column('note', sa.String(200)),
        sa.Column('created_at', sa.DateTime(timezone=True), **NOW),
    )
    op.create_table(
        'stripe_events',
        sa.Column('id', sa.String(100), primary_key=True),
        sa.Column('type', sa.String(80), nullable=False),
        sa.Column('processed_at', sa.DateTime(timezone=True), **NOW),
    )


def downgrade() -> None:
    op.drop_table('stripe_events')
    op.drop_table('credit_movements')
    op.drop_table('credit_lots')
    op.drop_table('purchases')
    op.drop_table('subscriptions')
    op.drop_column('organizations', 'stripe_customer_id')
