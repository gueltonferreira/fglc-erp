"""Seed roles, permissions and default users."""

import asyncio
import os

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.permissions import (
    PERMISSION_DEFINITIONS,
    ROLE_DEFINITIONS,
    ROLE_PERMISSIONS,
    RoleCode,
)
from app.models.rbac import Role, RolePermission
from app.models.real_estate import Permission
from app.models.user import User
from app.schemas.user import UserCreate
from app.services.user_service import UserService

DEFAULT_USERS = [
    {
        "email": os.getenv("ADMIN_EMAIL", "admin@fglc.com"),
        "password": os.getenv("ADMIN_PASSWORD", "Admin@123"),
        "full_name": os.getenv("ADMIN_NAME", "Administrador FGLC"),
        "role": RoleCode.ADMINISTRADOR,
        "is_superuser": True,
    },
    {
        "email": os.getenv("GERENTE_EMAIL", "gerente@fglc.com"),
        "password": os.getenv("GERENTE_PASSWORD", "Gerente@123"),
        "full_name": os.getenv("GERENTE_NAME", "Gerente FGLC"),
        "role": RoleCode.GERENTE,
        "is_superuser": False,
    },
    {
        "email": os.getenv("COMERCIAL_EMAIL", "comercial@fglc.com"),
        "password": os.getenv("COMERCIAL_PASSWORD", "Comercial@123"),
        "full_name": os.getenv("COMERCIAL_NAME", "Comercial FGLC"),
        "role": RoleCode.COMERCIAL,
        "is_superuser": False,
    },
    {
        "email": os.getenv("CAIXA_EMAIL", "caixa@fglc.com"),
        "password": os.getenv("CAIXA_PASSWORD", "Caixa@123"),
        "full_name": os.getenv("CAIXA_NAME", "Caixa FGLC"),
        "role": RoleCode.CAIXA,
        "is_superuser": False,
    },
]


async def seed_permissions(session) -> dict[str, Permission]:
    permission_map: dict[str, Permission] = {}

    for item in PERMISSION_DEFINITIONS:
        result = await session.execute(select(Permission).where(Permission.code == item["code"]))
        permission = result.scalar_one_or_none()

        if permission is None:
            permission = Permission(
                code=item["code"],
                name=item["name"],
                module=item["module"],
                description=item.get("description"),
            )
            session.add(permission)
            await session.flush()

        permission_map[item["code"]] = permission

    return permission_map


async def seed_roles(session, permission_map: dict[str, Permission]) -> dict[str, Role]:
    role_map: dict[str, Role] = {}

    for item in ROLE_DEFINITIONS:
        result = await session.execute(select(Role).where(Role.code == item["code"]))
        role = result.scalar_one_or_none()

        if role is None:
            role = Role(
                code=item["code"],
                name=item["name"],
                description=item["description"],
            )
            session.add(role)
            await session.flush()

        role_map[item["code"]] = role

        assigned_codes = ROLE_PERMISSIONS[RoleCode(item["code"])]
        for code in assigned_codes:
            permission = permission_map[str(code)]
            link_result = await session.execute(
                select(RolePermission).where(
                    RolePermission.role_id == role.id,
                    RolePermission.permission_id == permission.id,
                )
            )
            if link_result.scalar_one_or_none() is None:
                session.add(RolePermission(role_id=role.id, permission_id=permission.id))

    return role_map


async def seed_users(session, role_map: dict[str, Role]) -> None:
    for item in DEFAULT_USERS:
        result = await session.execute(select(User).where(User.email == item["email"]))
        existing = result.scalar_one_or_none()
        role = role_map[item["role"]]

        if existing:
            existing.role_id = role.id
            existing.is_superuser = item["is_superuser"]
            print(f"User updated: {item['email']} -> {item['role']}")
            continue

        await UserService.create(
            session,
            UserCreate(
                email=item["email"],
                full_name=item["full_name"],
                password=item["password"],
            ),
            is_superuser=item["is_superuser"],
            role_id=role.id,
        )
        print(f"User created: {item['email']} -> {item['role']}")


async def seed_rbac() -> None:
    async with AsyncSessionLocal() as session:
        permission_map = await seed_permissions(session)
        role_map = await seed_roles(session, permission_map)
        await seed_users(session, role_map)
        await session.commit()
        print("RBAC seed completed successfully.")


if __name__ == "__main__":
    asyncio.run(seed_rbac())
