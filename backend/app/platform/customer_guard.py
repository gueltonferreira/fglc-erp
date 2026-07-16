"""Customer (tenant) vs Zentra Platform capability gates.

FGLC and other customers are tenants — they must never perform platform-admin
operations (tenants/orgs/workspaces/licensing/branding ownership/limit bypass).
"""

from __future__ import annotations

from fastapi import HTTPException, status

from app.core.permissions import (
    PLATFORM_PERMISSION_CODE_VALUES,
    RoleCode,
    is_platform_admin_role,
    is_platform_permission,
)
from app.models.user import User

CUSTOMER_FORBIDDEN_ACTIONS: dict[str, str] = {
    'create_tenant': 'Clientes não podem criar tenants. Contacte a Zentra.',
    'create_organization': 'Clientes não podem criar organizações. Contacte a Zentra.',
    'create_workspace': 'Clientes não podem criar workspaces. Contacte a Zentra.',
    'create_independent_project': (
        'Clientes não podem criar projectos independentes fora da organização. '
        'Solicite um empreendimento para aprovação Zentra.'
    ),
    'archive_organization': 'Clientes não podem arquivar organizações.',
    'delete_organization': 'Clientes não podem eliminar organizações.',
    'modify_licensing': 'Clientes não podem alterar licenciamento da plataforma.',
    'modify_branding_ownership': (
        'Clientes não podem alterar a propriedade de branding da plataforma.'
    ),
    'bypass_platform_limits': 'Clientes não podem ignorar limites da plataforma.',
}


def raise_customer_forbidden(action: str) -> None:
    detail = CUSTOMER_FORBIDDEN_ACTIONS.get(
        action,
        'Operação reservada à plataforma Zentra (PLATFORM_ADMIN).',
    )
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def assert_platform_admin_user(user: User, *, role_code: str | None = None) -> None:
    code = role_code
    if code is None and getattr(user, 'role', None) is not None:
        code = user.role.code
    if not is_platform_admin_role(code):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Apenas PLATFORM_ADMIN pode executar esta operação.',
        )


def strip_platform_permissions(codes: set[str] | list[str]) -> set[str]:
    return {c for c in codes if c not in PLATFORM_PERMISSION_CODE_VALUES}


def reject_platform_permissions_for_customer(codes: set[str] | list[str]) -> None:
    forbidden = {c for c in codes if is_platform_permission(c)}
    if forbidden:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                'Permissões de plataforma Zentra não podem ser atribuídas a perfis '
                f'de cliente: {", ".join(sorted(forbidden))}'
            ),
        )


def reject_platform_admin_role_assignment(
    *,
    target_role_code: str | None,
    actor_role_code: str | None,
) -> None:
    if target_role_code != RoleCode.PLATFORM_ADMIN:
        return
    if not is_platform_admin_role(actor_role_code):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Apenas PLATFORM_ADMIN pode atribuir o perfil platform_admin.',
        )
