"""Zentra multi-tenancy foundation: tenants table + tenant_id on core entities."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '029'
down_revision = '028'
branch_labels = None
depends_on = None

FGLC_TENANT_ID = 'a0000000-0000-4000-8000-0000000000f1'


def _drop_unique_if_exists(table: str, *names: str) -> None:
    for name in names:
        op.execute(
            sa.text(
                f'ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}'
            )
        )
        op.execute(sa.text(f'DROP INDEX IF EXISTS {name}'))


def upgrade() -> None:
    op.create_table(
        'tenants',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column('slug', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('client_pack', sa.String(length=64), nullable=False, server_default='generic'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('config', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('slug', name='uq_tenants_slug'),
    )
    op.create_index('ix_tenants_slug', 'tenants', ['slug'])
    op.create_index('ix_tenants_client_pack', 'tenants', ['client_pack'])
    op.create_index('ix_tenants_active_not_deleted', 'tenants', ['is_active', 'deleted_at'])
    op.create_index('ix_tenants_deleted_at', 'tenants', ['deleted_at'])

    op.execute(
        sa.text(
            f"""
            INSERT INTO tenants (id, slug, name, client_pack, is_active, config, created_at, updated_at)
            VALUES (
                '{FGLC_TENANT_ID}'::uuid,
                'fglc',
                'FGLC ERP',
                'fglc',
                true,
                '{{"bootstrap": true}}'::jsonb,
                now(),
                now()
            )
            ON CONFLICT (id) DO NOTHING
            """
        )
    )

    # ── users ────────────────────────────────────────────────────────────
    op.add_column('users', sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.execute(sa.text(f"UPDATE users SET tenant_id = '{FGLC_TENANT_ID}'::uuid"))
    op.alter_column('users', 'tenant_id', nullable=False)
    op.create_foreign_key('fk_users_tenant_id', 'users', 'tenants', ['tenant_id'], ['id'], ondelete='RESTRICT')
    op.create_index('ix_users_tenant_id', 'users', ['tenant_id'])
    _drop_unique_if_exists('users', 'users_email_key', 'ix_users_email')
    op.execute(sa.text('CREATE INDEX IF NOT EXISTS ix_users_email ON users (email)'))
    op.create_unique_constraint('uq_users_tenant_email', 'users', ['tenant_id', 'email'])

    # ── company_settings ─────────────────────────────────────────────────
    op.add_column('company_settings', sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.execute(sa.text(f"UPDATE company_settings SET tenant_id = '{FGLC_TENANT_ID}'::uuid"))
    op.alter_column('company_settings', 'tenant_id', nullable=False)
    op.create_foreign_key(
        'fk_company_settings_tenant_id',
        'company_settings',
        'tenants',
        ['tenant_id'],
        ['id'],
        ondelete='RESTRICT',
    )
    op.create_index('ix_company_settings_tenant_id', 'company_settings', ['tenant_id'])
    _drop_unique_if_exists('company_settings', 'uq_company_settings_singleton')
    op.create_unique_constraint('uq_company_settings_tenant', 'company_settings', ['tenant_id'])

    # ── developments ─────────────────────────────────────────────────────
    op.add_column('developments', sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.execute(sa.text(f"UPDATE developments SET tenant_id = '{FGLC_TENANT_ID}'::uuid"))
    op.alter_column('developments', 'tenant_id', nullable=False)
    op.create_foreign_key(
        'fk_developments_tenant_id',
        'developments',
        'tenants',
        ['tenant_id'],
        ['id'],
        ondelete='RESTRICT',
    )
    op.create_index('ix_developments_tenant_id', 'developments', ['tenant_id'])
    _drop_unique_if_exists('developments', 'developments_code_key', 'ix_developments_code')
    op.execute(sa.text('CREATE INDEX IF NOT EXISTS ix_developments_code ON developments (code)'))
    op.create_unique_constraint('uq_developments_tenant_code', 'developments', ['tenant_id', 'code'])

    # ── clients ──────────────────────────────────────────────────────────
    op.add_column('clients', sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.execute(sa.text(f"UPDATE clients SET tenant_id = '{FGLC_TENANT_ID}'::uuid"))
    op.alter_column('clients', 'tenant_id', nullable=False)
    op.create_foreign_key(
        'fk_clients_tenant_id',
        'clients',
        'tenants',
        ['tenant_id'],
        ['id'],
        ondelete='RESTRICT',
    )
    op.create_index('ix_clients_tenant_id', 'clients', ['tenant_id'])
    _drop_unique_if_exists('clients', 'clients_client_number_key', 'ix_clients_client_number')
    op.execute(sa.text('CREATE INDEX IF NOT EXISTS ix_clients_client_number ON clients (client_number)'))
    op.create_unique_constraint(
        'uq_clients_tenant_client_number',
        'clients',
        ['tenant_id', 'client_number'],
    )


def downgrade() -> None:
    op.drop_constraint('uq_clients_tenant_client_number', 'clients', type_='unique')
    op.drop_constraint('fk_clients_tenant_id', 'clients', type_='foreignkey')
    op.drop_index('ix_clients_tenant_id', table_name='clients')
    op.drop_column('clients', 'tenant_id')

    op.drop_constraint('uq_developments_tenant_code', 'developments', type_='unique')
    op.drop_constraint('fk_developments_tenant_id', 'developments', type_='foreignkey')
    op.drop_index('ix_developments_tenant_id', table_name='developments')
    op.drop_column('developments', 'tenant_id')

    op.drop_constraint('uq_company_settings_tenant', 'company_settings', type_='unique')
    op.drop_constraint('fk_company_settings_tenant_id', 'company_settings', type_='foreignkey')
    op.drop_index('ix_company_settings_tenant_id', table_name='company_settings')
    op.drop_column('company_settings', 'tenant_id')
    op.create_unique_constraint('uq_company_settings_singleton', 'company_settings', ['singleton_key'])

    op.drop_constraint('uq_users_tenant_email', 'users', type_='unique')
    op.drop_constraint('fk_users_tenant_id', 'users', type_='foreignkey')
    op.drop_index('ix_users_tenant_id', table_name='users')
    op.drop_column('users', 'tenant_id')
    op.create_unique_constraint('users_email_key', 'users', ['email'])

    op.drop_table('tenants')
