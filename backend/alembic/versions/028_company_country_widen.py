"""Widen company_settings.country for full country names."""

from alembic import op
import sqlalchemy as sa

revision = '028'
down_revision = '027'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        'company_settings',
        'country',
        existing_type=sa.String(length=2),
        type_=sa.String(length=120),
        existing_nullable=False,
        server_default='MZ',
    )


def downgrade() -> None:
    op.alter_column(
        'company_settings',
        'country',
        existing_type=sa.String(length=120),
        type_=sa.String(length=2),
        existing_nullable=False,
        server_default='MZ',
    )
