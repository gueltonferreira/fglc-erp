"""Motor de matching de políticas de aprovação."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.approvals import ApprovalPolicy


class PolicyEngine:
    """Avalia condições JSON e selecciona a política activa de maior prioridade."""

    CONDITION_KEYS = ('min_amount', 'max_amount', 'min_discount_pct')

    @staticmethod
    def conditions_met(conditions: dict[str, Any] | None, context: dict[str, Any] | None) -> bool:
        if not conditions:
            return True
        ctx = context or {}
        if 'min_amount' in conditions:
            amount = PolicyEngine._as_float(ctx.get('amount', ctx.get('min_amount')))
            if amount is None or amount < float(conditions['min_amount']):
                return False
        if 'max_amount' in conditions:
            amount = PolicyEngine._as_float(ctx.get('amount', ctx.get('max_amount')))
            if amount is None or amount > float(conditions['max_amount']):
                return False
        if 'min_discount_pct' in conditions:
            discount = PolicyEngine._as_float(
                ctx.get('discount_pct', ctx.get('min_discount_pct'))
            )
            if discount is None or discount < float(conditions['min_discount_pct']):
                return False
        return True

    @staticmethod
    def _as_float(value: Any) -> float | None:
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    async def match_policy(
        db: AsyncSession,
        operation_code: str,
        context: dict[str, Any] | None = None,
    ) -> ApprovalPolicy | None:
        """Retorna a política activa de menor `priority` que satisfaz as condições.

        Sem match → None (auto-allow / sem aprovação necessária).
        """
        result = await db.execute(
            select(ApprovalPolicy)
            .options(
                selectinload(ApprovalPolicy.steps),
                selectinload(ApprovalPolicy.escalation_path),
            )
            .where(
                ApprovalPolicy.operation_code == operation_code,
                ApprovalPolicy.is_active.is_(True),
                ApprovalPolicy.deleted_at.is_(None),
            )
            .order_by(ApprovalPolicy.priority.asc(), ApprovalPolicy.created_at.asc())
        )
        policies = list(result.scalars().unique().all())
        for policy in policies:
            if PolicyEngine.conditions_met(policy.conditions, context):
                return policy
        return None
