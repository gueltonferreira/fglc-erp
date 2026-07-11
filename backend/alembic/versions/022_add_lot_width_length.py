"""Add optional width and length to lots."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = '022'
down_revision = '021'
branch_labels = None
depends_on = None


def _lot_columns() -> set[str]:
    bind = op.get_bind()
    return {column['name'] for column in inspect(bind).get_columns('lots')}


def _constraint_exists(name: str) -> bool:
    bind = op.get_bind()
    for constraint in inspect(bind).get_check_constraints('lots'):
        if constraint['name'] == name:
            return True
    return False


def upgrade() -> None:
    columns = _lot_columns()

    if 'width' not in columns:
        op.add_column('lots', sa.Column('width', sa.Numeric(10, 2), nullable=True))
    if 'length' not in columns:
        op.add_column('lots', sa.Column('length', sa.Numeric(10, 2), nullable=True))

    if not _constraint_exists('ck_lots_width_positive'):
        op.create_check_constraint(
            'ck_lots_width_positive',
            'lots',
            'width IS NULL OR width > 0',
        )
    if not _constraint_exists('ck_lots_length_positive'):
        op.create_check_constraint(
            'ck_lots_length_positive',
            'lots',
            'length IS NULL OR length > 0',
        )


def downgrade() -> None:
    if _constraint_exists('ck_lots_length_positive'):
        op.drop_constraint('ck_lots_length_positive', 'lots', type_='check')
    if _constraint_exists('ck_lots_width_positive'):
        op.drop_constraint('ck_lots_width_positive', 'lots', type_='check')

    columns = _lot_columns()
    if 'length' in columns:
        op.drop_column('lots', 'length')
    if 'width' in columns:
        op.drop_column('lots', 'width')
