"""Seed roles, permissions and default users."""

import asyncio
import os

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.permissions import RoleCode
from app.core.rbac_sync import sync_rbac_catalog_async
from app.models.rbac import Role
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


async def _load_role_map(session) -> dict[str, Role]:
    result = await session.execute(select(Role).where(Role.deleted_at.is_(None)))
    return {role.code: role for role in result.scalars().all()}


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
        await sync_rbac_catalog_async(session)
        role_map = await _load_role_map(session)
        await seed_users(session, role_map)
        await session.commit()
        print("RBAC seed completed successfully.")


if __name__ == "__main__":
    asyncio.run(seed_rbac())
