"""Porfa: encargos, contactos de confianza, familia y preferencias

Revision ID: 0028
Revises: 0027
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = '0028'
down_revision = '0027'
branch_labels = None
depends_on = None


def _pk():
    return sa.Column('id', pg.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()'))


def _org():
    return sa.Column('organization_id', pg.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False)


def _now():
    return sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    op.create_table('contactos', _pk(), _org(),
        sa.Column('categoria', sa.String(12), nullable=False), sa.Column('tipo', sa.String(60), nullable=False),
        sa.Column('nombre', sa.String(120), nullable=False),
        sa.Column('pais', sa.String(2), nullable=False, server_default=sa.text("'MX'")),
        sa.Column('telefono_e164', sa.String(20), nullable=False),
        sa.Column('canal', sa.String(10), nullable=False, server_default=sa.text("'whatsapp'")),
        sa.Column('con_quien', sa.String(120)), sa.Column('notas', sa.Text()), _now())
    op.create_index('ix_contactos_organization_id', 'contactos', ['organization_id'])
    op.create_table('familiares', _pk(), _org(),
        sa.Column('clase', sa.String(10), nullable=False), sa.Column('nombre', sa.String(80), nullable=False),
        sa.Column('detalle', sa.String(60)), sa.Column('raza', sa.String(60)), sa.Column('edad', sa.String(20)),
        sa.Column('notas', sa.Text()), _now())
    op.create_index('ix_familiares_organization_id', 'familiares', ['organization_id'])
    op.create_table('preferencias',
        sa.Column('user_id', pg.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('recordar_dia_antes', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('recordar_hora_antes', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('tope_gasto', sa.Integer(), nullable=False, server_default=sa.text('800')),
        sa.Column('forma_pedir', sa.String(8), nullable=False, server_default=sa.text("'paso'")),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_table('encargos', _pk(), _org(),
        sa.Column('created_by', pg.UUID(as_uuid=True), sa.ForeignKey('users.id')),
        sa.Column('tipo', sa.String(10), nullable=False), sa.Column('subtipo', sa.String(60)),
        sa.Column('que', sa.Text(), nullable=False),
        sa.Column('familiar_id', pg.UUID(as_uuid=True), sa.ForeignKey('familiares.id', ondelete='SET NULL')),
        sa.Column('modo', sa.String(10), nullable=False, server_default=sa.text("'contacto'")),
        sa.Column('contacto_id', pg.UUID(as_uuid=True), sa.ForeignKey('contactos.id', ondelete='SET NULL')),
        sa.Column('destino_nombre', sa.String(120)), sa.Column('destino_telefono', sa.String(20)),
        sa.Column('cuando_texto', sa.String(120)),
        sa.Column('property_id', pg.UUID(as_uuid=True), sa.ForeignKey('properties.id', ondelete='SET NULL')),
        sa.Column('estado', sa.String(12), nullable=False, server_default=sa.text("'borrador'")),
        sa.Column('vueltas', pg.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('resultado', pg.JSONB()),
        sa.Column('inicio', sa.DateTime(timezone=True)), sa.Column('fin', sa.DateTime(timezone=True)),
        sa.Column('mandato_at', sa.DateTime(timezone=True)),
        sa.Column('creditos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('nota_operador', sa.Text()), _now(),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index('ix_encargos_organization_id', 'encargos', ['organization_id'])
    op.create_index('ix_encargos_estado', 'encargos', ['estado'])
    op.create_index('ix_encargos_inicio', 'encargos', ['inicio'])


def downgrade() -> None:
    for t in ('encargos', 'preferencias', 'familiares', 'contactos'):
        op.drop_table(t)
