"""Development financial obligations — database migration."""

from __future__ import annotations

import json

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '034'
down_revision = '033'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'development_financial_obligations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            'tenant_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('tenants.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'development_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('developments.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='active'),
        sa.Column('calculation_rule_type', sa.String(60), nullable=False),
        sa.Column('rule_config', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column(
            'created_by_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('users.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column(
            'updated_by_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('users.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_dev_obligations_development', 'development_financial_obligations', ['development_id'])
    op.create_index('ix_dev_obligations_status', 'development_financial_obligations', ['status', 'deleted_at'])
    op.create_index('ix_dev_obligations_tenant', 'development_financial_obligations', ['tenant_id'])

    op.create_table(
        'development_obligation_payments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            'obligation_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('development_financial_obligations.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column('payment_date', sa.Date(), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('payment_method', sa.String(40), nullable=False),
        sa.Column('bank', sa.String(120), nullable=True),
        sa.Column('reference', sa.String(120), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column(
            'registered_by_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('users.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        'ix_dev_obligation_payments_obligation',
        'development_obligation_payments',
        ['obligation_id', 'deleted_at'],
    )
    op.create_index('ix_dev_obligation_payments_date', 'development_obligation_payments', ['payment_date'])

    op.create_table(
        'development_obligation_payment_attachments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            'payment_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('development_obligation_payments.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column('file_name', sa.String(255), nullable=False),
        sa.Column('file_path', sa.String(500), nullable=False),
        sa.Column('mime_type', sa.String(120), nullable=True),
        sa.Column('file_size', sa.Integer(), nullable=False, server_default='0'),
        sa.Column(
            'uploaded_by_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('users.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        'ix_dev_obligation_attachments_payment',
        'development_obligation_payment_attachments',
        ['payment_id', 'deleted_at'],
    )

    op.create_table(
        'development_obligation_lot_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            'obligation_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('development_financial_obligations.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column(
            'lot_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('lots.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column('event_type', sa.String(30), nullable=False, server_default='lot_sold'),
        sa.Column('amount_added', sa.Numeric(14, 2), nullable=False),
        sa.Column('recorded_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('obligation_id', 'lot_id', name='uq_dev_obligation_lot_event'),
    )
    op.create_index(
        'ix_dev_obligation_lot_events_obligation',
        'development_obligation_lot_events',
        ['obligation_id'],
    )

    rule_config = json.dumps({'amount_per_lot': '150000.00'})
    op.execute(
        sa.text(
            """
            INSERT INTO development_financial_obligations (
                id, tenant_id, development_id, name, description, status,
                calculation_rule_type, rule_config, created_at, updated_at
            )
            SELECT
                gen_random_uuid(),
                d.tenant_id,
                d.id,
                'Vila Cumbula',
                'Obrigação financeira de 150.000 MZN por lote vendido — Vila Cumbula',
                'active',
                'fixed_per_sold_lot',
                CAST(:rule_config AS jsonb),
                now(),
                now()
            FROM developments d
            WHERE d.code = 'VILA-CUMBULA'
              AND d.deleted_at IS NULL
              AND NOT EXISTS (
                SELECT 1 FROM development_financial_obligations o
                WHERE o.development_id = d.id
                  AND o.deleted_at IS NULL
                  AND o.name = 'Vila Cumbula'
              )
            """
        ).bindparams(rule_config=rule_config)
    )

    op.execute(
        sa.text(
            """
            INSERT INTO development_obligation_lot_events (
                id, obligation_id, lot_id, event_type, amount_added, recorded_at, created_at, updated_at
            )
            SELECT
                gen_random_uuid(),
                o.id,
                l.id,
                'lot_sold',
                CAST(o.rule_config->>'amount_per_lot' AS numeric),
                now(),
                now(),
                now()
            FROM development_financial_obligations o
            JOIN lots l ON l.development_id = o.development_id
            WHERE o.deleted_at IS NULL
              AND o.status = 'active'
              AND l.deleted_at IS NULL
              AND l.status = 'sold'
              AND NOT EXISTS (
                SELECT 1 FROM development_obligation_lot_events e
                WHERE e.obligation_id = o.id AND e.lot_id = l.id
              )
            """
        )
    )


def downgrade() -> None:
    op.drop_table('development_obligation_lot_events')
    op.drop_table('development_obligation_payment_attachments')
    op.drop_table('development_obligation_payments')
    op.drop_table('development_financial_obligations')
