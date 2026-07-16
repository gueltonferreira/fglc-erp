"""Lot Sale notifications — durable in-app delivery regression."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.notification import Notification
from app.models.user import User
from app.modules.notifications.dispatcher import (
    NotificationChannel,
    NotificationDispatcher,
    NotificationMessage,
)
from app.modules.workflow.domain.events import WorkflowStateChanged
from app.modules.workflow.infrastructure.events.notification_handlers import (
    handle_workflow_event,
)
from app.platform.tenancy.context import tenant_context
from app.platform.tenancy.service import ensure_default_tenant, tenant_to_context


@pytest.mark.asyncio
async def test_in_app_notification_is_persisted():
    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        await db.commit()
    with tenant_context(tenant_to_context(tenant)):
        async with AsyncSessionLocal() as db:
            user = (
                await db.execute(select(User).where(User.deleted_at.is_(None)).limit(1))
            ).scalar_one_or_none()
            if not user:
                pytest.skip('no user')
            wf_id = uuid4()
            await NotificationDispatcher.send(
                db,
                NotificationMessage(
                    title='Teste Lot Sale',
                    body='Notificação de regressão',
                    channel=NotificationChannel.IN_APP,
                    recipient_user_id=user.id,
                    entity_type='workflow_instance',
                    entity_id=wf_id,
                ),
            )
            await db.commit()
            row = (
                await db.execute(
                    select(Notification).where(
                        Notification.entity_id == wf_id,
                        Notification.user_id == user.id,
                        Notification.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            assert row is not None
            assert row.title == 'Teste Lot Sale'
            row.soft_delete()
            await db.commit()


@pytest.mark.asyncio
async def test_workflow_state_changed_emits_notification():
    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        await db.commit()
    with tenant_context(tenant_to_context(tenant)):
        async with AsyncSessionLocal() as db:
            user = (
                await db.execute(select(User).where(User.deleted_at.is_(None)).limit(1))
            ).scalar_one_or_none()
            if not user:
                pytest.skip('no user')
            wf_id = uuid4()
            event = WorkflowStateChanged(
                aggregate_id=wf_id,
                from_state='reservation',
                to_state='entrada_recebida',
                user_id=user.id,
            )
            await handle_workflow_event(db, event)
            await db.commit()
            row = (
                await db.execute(
                    select(Notification).where(
                        Notification.entity_id == wf_id,
                        Notification.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            assert row is not None
            assert 'entrada_recebida' in row.body
            row.soft_delete()
            await db.commit()


@pytest.mark.asyncio
async def test_workflow_notifies_owner_not_only_actor():
    """When caixa/admin advances a sale, the commercial owner must still be notified."""
    from datetime import UTC, datetime

    from app.models.workflow import WorkflowInstance
    from app.modules.workflow.definitions.sale_lot_states import SaleLotState

    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        await db.commit()
    with tenant_context(tenant_to_context(tenant)):
        async with AsyncSessionLocal() as db:
            users = (
                await db.execute(select(User).where(User.deleted_at.is_(None)).limit(2))
            ).scalars().all()
            if len(users) < 2:
                pytest.skip('need 2 users')
            owner, actor = users[0], users[1]
            wf = WorkflowInstance(
                reference_number=f'WF-NOTIF-{uuid4().hex[:8]}',
                workflow_type='sale_lot',
                current_state=SaleLotState.RESERVATION,
                subject_type='lead',
                subject_id=uuid4(),
                owner_id=owner.id,
                started_by_id=owner.id,
                version=1,
            )
            db.add(wf)
            await db.flush()
            event = WorkflowStateChanged(
                aggregate_id=wf.id,
                from_state='reservation',
                to_state='entrada_recebida',
                user_id=actor.id,
            )
            await handle_workflow_event(db, event)
            await db.commit()
            rows = (
                await db.execute(
                    select(Notification).where(
                        Notification.entity_id == wf.id,
                        Notification.deleted_at.is_(None),
                    )
                )
            ).scalars().all()
            recipients = {r.user_id for r in rows}
            assert owner.id in recipients
            assert actor.id in recipients
            for row in rows:
                row.soft_delete()
            wf.current_state = SaleLotState.CANCELLED
            wf.cancelled_at = datetime.now(UTC)
            wf.cancelled_reason = 'test cleanup'
            await db.commit()
