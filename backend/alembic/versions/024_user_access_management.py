"""User & access management fields."""

from alembic import op
import sqlalchemy as sa

revision = '024'
down_revision = '023'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('phone', sa.String(length=50), nullable=True))
    op.add_column('users', sa.Column('department', sa.String(length=120), nullable=True))
    op.add_column('users', sa.Column('position', sa.String(length=120), nullable=True))
    op.add_column('users', sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        'users',
        sa.Column('must_change_password', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    )
    op.add_column(
        'users',
        sa.Column('failed_login_attempts', sa.Integer(), server_default=sa.text('0'), nullable=False),
    )
    op.add_column('users', sa.Column('locked_until', sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        'roles',
        sa.Column('is_system', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    )
    op.execute(
        """
        UPDATE roles SET is_system = true
        WHERE code IN (
            'administrador', 'diretor', 'gerente', 'comercial',
            'financeiro', 'juridico', 'caixa'
        )
        """
    )


def downgrade() -> None:
    op.drop_column('roles', 'is_system')
    op.drop_column('users', 'locked_until')
    op.drop_column('users', 'failed_login_attempts')
    op.drop_column('users', 'must_change_password')
    op.drop_column('users', 'last_login_at')
    op.drop_column('users', 'position')
    op.drop_column('users', 'department')
    op.drop_column('users', 'phone')
