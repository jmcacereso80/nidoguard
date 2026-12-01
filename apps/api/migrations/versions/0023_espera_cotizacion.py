"""Tiempo maximo de espera de cotizaciones, en horas, que elige la persona al pedirlas."""
import sqlalchemy as sa
from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("service_requests", sa.Column("max_wait_hours", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("service_requests", "max_wait_hours")
