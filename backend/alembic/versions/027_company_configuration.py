"""Company Configuration Alembic migration 027."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '027'
down_revision = '026'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'company_settings',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('singleton_key', sa.String(40), nullable=False, server_default='default'),
        sa.Column('legal_name', sa.String(200), nullable=False, server_default='FGLC Grupo'),
        sa.Column('trade_name', sa.String(200), nullable=False, server_default='FGLC ERP'),
        sa.Column('nuit', sa.String(20), nullable=True),
        sa.Column('commercial_registry', sa.String(80), nullable=True),
        sa.Column('industry', sa.String(120), nullable=True),
        sa.Column('founded_year', sa.Integer(), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('logo_url', sa.String(500), nullable=True),
        sa.Column('favicon_url', sa.String(500), nullable=True),
        sa.Column('primary_color', sa.String(20), nullable=False, server_default='#1B4D3E'),
        sa.Column('secondary_color', sa.String(20), nullable=False, server_default='#C4A35A'),
        sa.Column('accent_color', sa.String(20), nullable=True),
        sa.Column('address_line1', sa.String(255), nullable=True),
        sa.Column('address_line2', sa.String(255), nullable=True),
        sa.Column('city', sa.String(120), nullable=True),
        sa.Column('province', sa.String(120), nullable=True),
        sa.Column('postal_code', sa.String(30), nullable=True),
        sa.Column('country', sa.String(2), nullable=False, server_default='MZ'),
        sa.Column('phone', sa.String(40), nullable=True),
        sa.Column('mobile', sa.String(40), nullable=True),
        sa.Column('email', sa.String(255), nullable=True),
        sa.Column('support_email', sa.String(255), nullable=True),
        sa.Column('website', sa.String(255), nullable=True),
        sa.Column('banking', postgresql.JSONB(), nullable=True),
        sa.Column('financial_defaults', postgresql.JSONB(), nullable=True),
        sa.Column('document_numbering', postgresql.JSONB(), nullable=True),
        sa.Column('contract_templates', postgresql.JSONB(), nullable=True),
        sa.Column('email_config', postgresql.JSONB(), nullable=True),
        sa.Column('whatsapp_config', postgresql.JSONB(), nullable=True),
        sa.Column('google_maps_config', postgresql.JSONB(), nullable=True),
        sa.Column('approval_defaults', postgresql.JSONB(), nullable=True),
        sa.Column('backup_settings', postgresql.JSONB(), nullable=True),
        sa.Column('security_settings', postgresql.JSONB(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('updated_by_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('singleton_key', name='uq_company_settings_singleton'),
    )
    op.create_index('ix_company_settings_deleted_at', 'company_settings', ['deleted_at'])


def downgrade() -> None:
    op.drop_index('ix_company_settings_deleted_at', table_name='company_settings')
    op.drop_table('company_settings')
