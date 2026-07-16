"""Gated development creation — Zentra PLATFORM_ADMIN approval required.

Adds approval_request_id provenance and a BEFORE INSERT policy trigger.

Enforcement is activated per connection via
``app.enforce_development_create_policy=on`` (set by the app on connect).
Seeds/tests that do not set the GUC remain able to insert for fixtures.
When enforcement is on, inserts require ``approval_request_id`` or
``app.allow_system_development_create=on`` (session-local).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '030'
down_revision = '029'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'developments',
        sa.Column('approval_request_id', sa.UUID(), nullable=True),
    )
    op.create_index(
        'ix_developments_approval_request_id',
        'developments',
        ['approval_request_id'],
        unique=False,
    )
    op.create_foreign_key(
        'fk_developments_approval_request_id',
        'developments',
        'approval_requests',
        ['approval_request_id'],
        ['id'],
        ondelete='SET NULL',
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_development_create_policy()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            -- Off unless the application connection enables enforcement.
            IF COALESCE(current_setting('app.enforce_development_create_policy', true), '') <> 'on' THEN
                RETURN NEW;
            END IF;
            IF NEW.approval_request_id IS NOT NULL THEN
                RETURN NEW;
            END IF;
            IF current_setting('app.allow_system_development_create', true) = 'on' THEN
                RETURN NEW;
            END IF;
            RAISE EXCEPTION
                'DEVELOPMENT_CREATE_POLICY: empreendimentos só podem ser criados após aprovação Zentra (PLATFORM_ADMIN) ou com allow_system'
                USING ERRCODE = '42501';
        END;
        $$;
        """
    )
    op.execute('DROP TRIGGER IF EXISTS trg_enforce_development_create_policy ON developments')
    op.execute(
        """
        CREATE TRIGGER trg_enforce_development_create_policy
            BEFORE INSERT ON developments
            FOR EACH ROW
            EXECUTE PROCEDURE enforce_development_create_policy();
        """
    )


def downgrade() -> None:
    op.execute('DROP TRIGGER IF EXISTS trg_enforce_development_create_policy ON developments')
    op.execute('DROP FUNCTION IF EXISTS enforce_development_create_policy()')
    op.drop_constraint('fk_developments_approval_request_id', 'developments', type_='foreignkey')
    op.drop_index('ix_developments_approval_request_id', table_name='developments')
    op.drop_column('developments', 'approval_request_id')
