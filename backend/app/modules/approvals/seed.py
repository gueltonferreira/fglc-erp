"""Seed do catálogo de operações e políticas por omissão."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.approvals import (
    ApprovalEscalationLevel,
    ApprovalEscalationPath,
    ApprovalOperation,
    ApprovalPolicy,
    ApprovalPolicyStep,
)
from app.modules.approvals.constants import (
    DEFAULT_ESCALATION_PATH_CODE,
    DEFAULT_SLA_MINUTES,
    OPERATION_CATALOG,
    ApprovalMode,
    OperationCode,
    ResolverType,
)

logger = logging.getLogger(__name__)

# Políticas default que exigem gerente
_DEFAULT_POLICY_OPS: list[tuple[str, str, dict | None]] = [
    (OperationCode.PAYMENT_REVERSE, 'Estorno de pagamento', None),
    (OperationCode.RECEIPT_CANCEL, 'Cancelamento de recibo', None),
    (OperationCode.CONTRACT_CANCEL, 'Cancelamento de contrato', None),
    (OperationCode.RESERVATION_CANCEL, 'Cancelamento de reserva', None),
    (OperationCode.SALE_CANCEL, 'Cancelamento de venda', None),
    (OperationCode.DISCOUNT_APPLY, 'Desconto ≥ 10%', {'min_discount_pct': 10}),
]

# Criação de empreendimento: apenas PLATFORM_ADMIN (Zentra)
_PLATFORM_POLICY_OPS: list[tuple[str, str, dict | None, str, str]] = [
    (
        OperationCode.DEVELOPMENT_CREATE,
        'Criação de empreendimento (Zentra)',
        None,
        'platform_admin',
        'Aprovação Zentra (PLATFORM_ADMIN)',
    ),
]

# Políticas criadas inactivas — activar manualmente (ex.: payment.register para E2E)
_INACTIVE_POLICY_OPS: list[tuple[str, str, dict | None]] = [
    (OperationCode.PAYMENT_REGISTER, 'Registo de pagamento', None),
    (OperationCode.PRICE_CHANGE, 'Alteração de preço de lote', None),
]


async def ensure_catalog(db: AsyncSession) -> int:
    """Upsert das operações do catálogo. Retorna nº de criadas/actualizadas."""
    touched = 0
    for item in OPERATION_CATALOG:
        result = await db.execute(
            select(ApprovalOperation).where(
                ApprovalOperation.code == item['code'],
                ApprovalOperation.deleted_at.is_(None),
            )
        )
        op = result.scalar_one_or_none()
        if op is None:
            db.add(
                ApprovalOperation(
                    code=item['code'],
                    name=item['name'],
                    description=item.get('description'),
                    module=item['module'],
                    is_active=True,
                )
            )
            touched += 1
        else:
            changed = False
            if op.name != item['name']:
                op.name = item['name']
                changed = True
            if op.module != item['module']:
                op.module = item['module']
                changed = True
            desc = item.get('description')
            if desc and op.description != desc:
                op.description = desc
                changed = True
            if not op.is_active:
                op.is_active = True
                changed = True
            if changed:
                touched += 1
    await db.flush()
    return touched


async def ensure_default_policies(db: AsyncSession) -> int:
    """Cria path default_managerial e políticas gerente para operações sensíveis."""
    path = await _ensure_escalation_path(db)
    created = 0
    for op_code, name, conditions in _DEFAULT_POLICY_OPS:
        policy_code = f'default_{op_code.replace(".", "_")}'
        existing = (
            await db.execute(
                select(ApprovalPolicy)
                .options(selectinload(ApprovalPolicy.steps))
                .where(
                    ApprovalPolicy.code == policy_code,
                    ApprovalPolicy.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if existing:
            continue

        policy = ApprovalPolicy(
            code=policy_code,
            name=name,
            description=f'Política padrão — aprovação de gerente para {op_code}',
            operation_code=op_code,
            mode=ApprovalMode.SEQUENTIAL,
            is_active=True,
            priority=100,
            conditions=conditions,
            required_approvals=1,
            sla_minutes=DEFAULT_SLA_MINUTES,
            escalation_path_id=path.id,
            auto_execute=True,
        )
        db.add(policy)
        await db.flush()
        db.add(
            ApprovalPolicyStep(
                policy_id=policy.id,
                step_order=1,
                name='Aprovação do gerente',
                resolver_type=ResolverType.ROLE,
                resolver_value='gerente',
                parallel_group=None,
                required_approvals=1,
                sla_minutes=DEFAULT_SLA_MINUTES,
            )
        )
        created += 1
    await db.flush()

    for op_code, name, conditions, resolver_role, step_name in _PLATFORM_POLICY_OPS:
        policy_code = f'zentra_{op_code.replace(".", "_")}'
        existing = (
            await db.execute(
                select(ApprovalPolicy)
                .options(selectinload(ApprovalPolicy.steps))
                .where(
                    ApprovalPolicy.code == policy_code,
                    ApprovalPolicy.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if existing:
            # Keep policy active and resolver locked to platform_admin (no customer bypass).
            if not existing.is_active:
                existing.is_active = True
            for step in existing.steps:
                if step.deleted_at is None:
                    step.resolver_type = ResolverType.ROLE
                    step.resolver_value = resolver_role
            continue

        policy = ApprovalPolicy(
            code=policy_code,
            name=name,
            description=f'Política Zentra — aprovação PLATFORM_ADMIN para {op_code}',
            operation_code=op_code,
            mode=ApprovalMode.SEQUENTIAL,
            is_active=True,
            priority=10,
            conditions=conditions,
            required_approvals=1,
            sla_minutes=DEFAULT_SLA_MINUTES,
            escalation_path_id=None,
            auto_execute=True,
        )
        db.add(policy)
        await db.flush()
        db.add(
            ApprovalPolicyStep(
                policy_id=policy.id,
                step_order=1,
                name=step_name,
                resolver_type=ResolverType.ROLE,
                resolver_value=resolver_role,
                parallel_group=None,
                required_approvals=1,
                sla_minutes=DEFAULT_SLA_MINUTES,
            )
        )
        created += 1
    await db.flush()

    for op_code, name, conditions in _INACTIVE_POLICY_OPS:
        policy_code = f'default_{op_code.replace(".", "_")}'
        existing = (
            await db.execute(
                select(ApprovalPolicy).where(
                    ApprovalPolicy.code == policy_code,
                    ApprovalPolicy.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if existing:
            continue

        policy = ApprovalPolicy(
            code=policy_code,
            name=name,
            description=f'Política padrão INACTIVA — {op_code} (activar manualmente)',
            operation_code=op_code,
            mode=ApprovalMode.SEQUENTIAL,
            is_active=False,
            priority=200,
            conditions=conditions,
            required_approvals=1,
            sla_minutes=DEFAULT_SLA_MINUTES,
            escalation_path_id=path.id,
            auto_execute=True,
        )
        db.add(policy)
        await db.flush()
        db.add(
            ApprovalPolicyStep(
                policy_id=policy.id,
                step_order=1,
                name='Aprovação do gerente',
                resolver_type=ResolverType.ROLE,
                resolver_value='gerente',
                parallel_group=None,
                required_approvals=1,
                sla_minutes=DEFAULT_SLA_MINUTES,
            )
        )
        created += 1
    await db.flush()
    return created


async def _ensure_escalation_path(db: AsyncSession) -> ApprovalEscalationPath:
    result = await db.execute(
        select(ApprovalEscalationPath)
        .options(selectinload(ApprovalEscalationPath.levels))
        .where(
            ApprovalEscalationPath.code == DEFAULT_ESCALATION_PATH_CODE,
            ApprovalEscalationPath.deleted_at.is_(None),
        )
    )
    path = result.scalar_one_or_none()
    if path is not None:
        if not path.levels:
            db.add(
                ApprovalEscalationLevel(
                    path_id=path.id,
                    level_order=1,
                    resolver_type=ResolverType.ROLE,
                    resolver_value='gerente',
                    sla_minutes=DEFAULT_SLA_MINUTES,
                )
            )
            db.add(
                ApprovalEscalationLevel(
                    path_id=path.id,
                    level_order=2,
                    resolver_type=ResolverType.ROLE,
                    resolver_value='administrador',
                    sla_minutes=DEFAULT_SLA_MINUTES,
                )
            )
            await db.flush()
        return path

    path = ApprovalEscalationPath(
        code=DEFAULT_ESCALATION_PATH_CODE,
        name='Escalação gerencial',
        description='gerente → administrador',
        is_active=True,
    )
    db.add(path)
    await db.flush()
    db.add(
        ApprovalEscalationLevel(
            path_id=path.id,
            level_order=1,
            resolver_type=ResolverType.ROLE,
            resolver_value='gerente',
            sla_minutes=DEFAULT_SLA_MINUTES,
        )
    )
    db.add(
        ApprovalEscalationLevel(
            path_id=path.id,
            level_order=2,
            resolver_type=ResolverType.ROLE,
            resolver_value='administrador',
            sla_minutes=DEFAULT_SLA_MINUTES,
        )
    )
    await db.flush()
    return path


async def ensure_approval_catalog(db: AsyncSession) -> dict[str, int]:
    """Bootstrap completo do Approval Engine (operações + políticas default)."""
    ops = await ensure_catalog(db)
    policies = await ensure_default_policies(db)
    logger.info('Approval catalog ensured: operations=%s policies=%s', ops, policies)
    return {'operations_touched': ops, 'policies_created': policies}
