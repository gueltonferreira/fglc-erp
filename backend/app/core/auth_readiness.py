"""Authentication readiness checks for startup validation and /health."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, decode_token, verify_password
from app.models.user import User
from app.services.permission_service import PermissionService

ADMIN_EMAIL = os.getenv('ADMIN_EMAIL', 'admin@fglc.com')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'Admin@123')


@dataclass(frozen=True)
class AuthReadinessSnapshot:
    ready: bool
    admin_email: str
    detail: str


_auth_snapshot: AuthReadinessSnapshot | None = None


def get_auth_health_snapshot() -> dict[str, Any]:
    if _auth_snapshot is None:
        return {
            'ready': False,
            'admin_email': ADMIN_EMAIL,
            'detail': 'Authentication readiness has not been assessed yet',
        }
    return {
        'ready': _auth_snapshot.ready,
        'admin_email': _auth_snapshot.admin_email,
        'detail': _auth_snapshot.detail,
    }


def _set_auth_snapshot(snapshot: AuthReadinessSnapshot) -> None:
    global _auth_snapshot
    _auth_snapshot = snapshot


async def assess_authentication_readiness(db: AsyncSession) -> AuthReadinessSnapshot:
    """Verify seeded admin credentials and JWT generation."""
    user = (
        await db.execute(
            select(User).where(User.email == ADMIN_EMAIL, User.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if user is None:
        raise RuntimeError(
            f'Admin user {ADMIN_EMAIL!r} not found. Run: python -m app.scripts.seed_rbac'
        )
    if not user.is_active:
        raise RuntimeError(f'Admin user {ADMIN_EMAIL!r} is inactive')
    if not user.is_superuser and not user.role_id:
        raise RuntimeError(f'Admin user {ADMIN_EMAIL!r} has no role assigned')
    if user.locked_until is not None:
        raise RuntimeError(f'Admin user {ADMIN_EMAIL!r} is locked')

    if not verify_password(ADMIN_PASSWORD, user.hashed_password):
        raise RuntimeError(
            f'ADMIN_PASSWORD does not match stored hash for {ADMIN_EMAIL!r}. '
            'Re-run seed_rbac or reset the admin password.'
        )

    user = await PermissionService.get_user_with_role(db, user.id)
    if user is None:
        raise RuntimeError(f'Admin user {ADMIN_EMAIL!r} could not be loaded with role')

    permissions = await PermissionService.get_user_permissions(db, user)
    role_code = user.role.code if user.role else None
    token = create_access_token(
        user.id,
        role=role_code,
        permissions=permissions,
        tenant_id=str(user.tenant_id),
    )
    payload = decode_token(token)
    if payload.get('type') != 'access':
        raise RuntimeError('Generated JWT is not an access token')
    if payload.get('sub') != str(user.id):
        raise RuntimeError('Generated JWT subject does not match admin user id')

    snapshot = AuthReadinessSnapshot(
        ready=True,
        admin_email=ADMIN_EMAIL,
        detail='Admin user verified; JWT generation round-trip OK',
    )
    _set_auth_snapshot(snapshot)
    return snapshot
