"""Sincronização idempotente do catálogo RBAC — única fonte de execução."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import (
    PERMISSION_DEFINITIONS,
    ROLE_DEFINITIONS,
    ROLE_PERMISSIONS,
    RoleCode,
)

_SYNC_PERMISSION = text(
    """
    INSERT INTO permissions (id, code, name, module, is_active, created_at, updated_at, deleted_at)
    VALUES (gen_random_uuid(), :code, :name, :module, true, now(), now(), NULL)
    ON CONFLICT (code) DO UPDATE SET
        name = EXCLUDED.name,
        module = EXCLUDED.module,
        is_active = true,
        deleted_at = NULL,
        updated_at = now()
    """
)

_SYNC_ROLE = text(
    """
    INSERT INTO roles (id, code, name, description, is_active, is_system, created_at, updated_at, deleted_at)
    VALUES (gen_random_uuid(), :code, :name, :description, true, true, now(), now(), NULL)
    ON CONFLICT (code) DO UPDATE SET
        name = EXCLUDED.name,
        description = EXCLUDED.description,
        is_active = true,
        is_system = true,
        deleted_at = NULL,
        updated_at = now()
    """
)

_SYNC_ROLE_PERMISSION = text(
    """
    INSERT INTO role_permissions (role_id, permission_id, created_at, updated_at, deleted_at)
    SELECT r.id, p.id, now(), now(), NULL
    FROM roles r
    JOIN permissions p ON p.code = :permission_code
    WHERE r.code = :role_code
    ON CONFLICT (role_id, permission_id) DO UPDATE SET
        deleted_at = NULL,
        updated_at = now()
    """
)

_PRUNE_ROLE_PERMISSIONS = text(
    """
    UPDATE role_permissions rp
    SET deleted_at = now(), updated_at = now()
    FROM roles r, permissions p
    WHERE rp.role_id = r.id
      AND rp.permission_id = p.id
      AND r.code = :role_code
      AND rp.deleted_at IS NULL
      AND NOT (p.code = ANY(:allowed_codes))
    """
)


def dedupe_permission_codes(codes: Iterable[str | RoleCode]) -> list[str]:
    """Preserva ordem e elimina duplicados — evita violações de PK em role_permissions."""
    seen: set[str] = set()
    ordered: list[str] = []
    for code in codes:
        normalized = str(code)
        if normalized not in seen:
            seen.add(normalized)
            ordered.append(normalized)
    return ordered


def sync_permissions(connection: Connection) -> None:
    for item in PERMISSION_DEFINITIONS:
        connection.execute(
            _SYNC_PERMISSION,
            {
                'code': item['code'],
                'name': item['name'],
                'module': item['module'],
            },
        )


def sync_roles(connection: Connection) -> None:
    for item in ROLE_DEFINITIONS:
        connection.execute(
            _SYNC_ROLE,
            {
                'code': item['code'],
                'name': item['name'],
                'description': item.get('description'),
            },
        )


def sync_role_permissions(connection: Connection) -> None:
    for item in ROLE_DEFINITIONS:
        role_code = RoleCode(item['code'])
        assigned = dedupe_permission_codes(ROLE_PERMISSIONS.get(role_code, []))
        for permission_code in assigned:
            connection.execute(
                _SYNC_ROLE_PERMISSION,
                {
                    'role_code': str(role_code),
                    'permission_code': permission_code,
                },
            )
        connection.execute(
            _PRUNE_ROLE_PERMISSIONS,
            {
                'role_code': str(role_code),
                'allowed_codes': assigned,
            },
        )


def sync_rbac_catalog(connection: Connection) -> None:
    """Sincroniza permissões, perfis e associações — seguro para reexecução."""
    sync_permissions(connection)
    sync_roles(connection)
    sync_role_permissions(connection)


async def sync_rbac_catalog_async(session: AsyncSession) -> None:
    """Versão async para scripts e serviços da aplicação."""
    conn = await session.connection()
    await conn.run_sync(lambda sync_conn: sync_rbac_catalog(sync_conn))
