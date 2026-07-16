"""Testes de sincronização idempotente do catálogo RBAC."""

import pytest
from sqlalchemy import func, select, text

from app.core.database import AsyncSessionLocal
from app.core.permissions import (
    PERMISSION_DEFINITIONS,
    ROLE_DEFINITIONS,
    ROLE_PERMISSIONS,
    PermissionCode,
    RoleCode,
    customer_permission_codes,
)
from app.core.rbac_sync import dedupe_permission_codes, sync_rbac_catalog, sync_rbac_catalog_async
from app.models.rbac import Role, RolePermission
from app.models.real_estate import Permission
from app.models.user import User
from app.services.permission_service import PermissionService


@pytest.mark.asyncio
async def test_dedupe_permission_codes_removes_duplicates():
    codes = dedupe_permission_codes(
        [
            PermissionCode.USERS_VIEW,
            PermissionCode.AUDIT_VIEW,
            PermissionCode.USERS_VIEW,
            PermissionCode.AUDIT_VIEW,
        ]
    )
    assert codes == ['users.view', 'audit.view']


@pytest.mark.asyncio
async def test_diretor_role_permissions_have_no_duplicates():
    director_codes = dedupe_permission_codes(ROLE_PERMISSIONS[RoleCode.DIRETOR])
    assert len(director_codes) == len(set(director_codes))


@pytest.mark.asyncio
async def test_sync_rbac_catalog_is_idempotent():
    async with AsyncSessionLocal() as session:
        conn = await session.connection()
        await conn.run_sync(lambda sync_conn: sync_rbac_catalog(sync_conn))
        await session.commit()

        perm_count = (await session.execute(select(func.count()).select_from(Permission))).scalar_one()
        role_count = (await session.execute(select(func.count()).select_from(Role))).scalar_one()
        link_count = (await session.execute(select(func.count()).select_from(RolePermission))).scalar_one()

        await sync_rbac_catalog_async(session)
        await session.commit()

        assert (await session.execute(select(func.count()).select_from(Permission))).scalar_one() == perm_count
        assert (await session.execute(select(func.count()).select_from(Role))).scalar_one() == role_count
        assert (await session.execute(select(func.count()).select_from(RolePermission))).scalar_one() == link_count


@pytest.mark.asyncio
async def test_sync_rbac_catalog_covers_all_definitions():
    async with AsyncSessionLocal() as session:
        await sync_rbac_catalog_async(session)
        await session.commit()

        db_codes = set((await session.execute(select(Permission.code))).scalars().all())
        expected_codes = {item['code'] for item in PERMISSION_DEFINITIONS}
        assert expected_codes.issubset(db_codes)

        db_roles = set((await session.execute(select(Role.code))).scalars().all())
        expected_roles = {item['code'] for item in ROLE_DEFINITIONS}
        assert expected_roles.issubset(db_roles)


@pytest.mark.asyncio
async def test_administrator_has_full_catalog_access():
    async with AsyncSessionLocal() as session:
        await sync_rbac_catalog_async(session)
        await session.commit()

        admin = (await session.execute(select(User).where(User.email == 'admin@fglc.com'))).scalar_one_or_none()
        if admin is None:
            pytest.skip('admin user not seeded')

        permissions = await PermissionService.get_user_permissions(session, admin)
        assert 'documents.create' in permissions
        assert 'services.create' in permissions
        assert len(permissions) == len(customer_permission_codes())
        assert 'platform.tenants.manage' not in permissions
        assert 'developments.approve' not in permissions


@pytest.mark.asyncio
async def test_gerente_has_documentation_permissions():
    async with AsyncSessionLocal() as session:
        await sync_rbac_catalog_async(session)
        await session.commit()

        role = (await session.execute(select(Role).where(Role.code == RoleCode.GERENTE))).scalar_one()
        links = (
            await session.execute(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(RolePermission.role_id == role.id, RolePermission.deleted_at.is_(None))
            )
        ).scalars().all()

        for code in ('documents.view', 'documents.create', 'documents.upload', 'services.view'):
            assert code in links


@pytest.mark.asyncio
async def test_comercial_role_lacks_financial_workflow_permission():
    async with AsyncSessionLocal() as session:
        await sync_rbac_catalog_async(session)
        await session.commit()

        role = (await session.execute(select(Role).where(Role.code == RoleCode.COMERCIAL))).scalar_one()
        links = (
            await session.execute(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(RolePermission.role_id == role.id, RolePermission.deleted_at.is_(None))
            )
        ).scalars().all()

        assert PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL.value not in links
        assert PermissionCode.WORKFLOW_SALES_TRANSITION.value in links
        assert PermissionCode.PAYMENTS_CREATE.value not in links
        assert PermissionCode.FINANCE_TASKS_CREATE.value in links
        # Lot Sale rollback: comercial must be able to *request* cancel (gateway + policy).
        assert PermissionCode.WORKFLOW_SALES_CANCEL.value in links
        assert PermissionCode.NOTIFICATIONS_VIEW.value in links


@pytest.mark.asyncio
async def test_get_user_permissions_ignores_soft_deleted_role_links():
    async with AsyncSessionLocal() as session:
        await sync_rbac_catalog_async(session)
        await session.commit()

        comercial = (await session.execute(select(User).where(User.email == 'comercial@fglc.com'))).scalar_one()
        perms = await PermissionService.get_user_permissions(session, comercial)
        assert PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL.value not in perms
        assert PermissionCode.WORKFLOW_SALES_CANCEL.value in perms
        assert PermissionCode.NOTIFICATIONS_VIEW.value in perms


@pytest.mark.asyncio
async def test_sync_via_raw_sql_on_conflict_is_safe():
    async with AsyncSessionLocal() as session:
        await sync_rbac_catalog_async(session)
        await session.commit()

        await session.execute(
            text(
                """
                INSERT INTO role_permissions (role_id, permission_id, created_at, updated_at, deleted_at)
                SELECT r.id, p.id, now(), now(), NULL
                FROM roles r
                JOIN permissions p ON p.code = 'documents.create'
                WHERE r.code = 'gerente'
                ON CONFLICT (role_id, permission_id) DO NOTHING
                """
            )
        )
        await session.commit()

        await sync_rbac_catalog_async(session)
        await session.commit()
