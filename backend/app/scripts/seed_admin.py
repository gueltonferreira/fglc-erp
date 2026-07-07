"""Seed default admin user for development."""

import asyncio
import os

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.user import User
from app.schemas.user import UserCreate
from app.services.user_service import UserService

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@fglc.com")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Admin@123")
ADMIN_NAME = os.getenv("ADMIN_NAME", "Administrador FGLC")


async def seed_admin() -> None:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.email == ADMIN_EMAIL))
        existing = result.scalar_one_or_none()

        if existing:
            print(f"Admin user already exists: {ADMIN_EMAIL}")
            return

        await UserService.create(
            session,
            UserCreate(
                email=ADMIN_EMAIL,
                full_name=ADMIN_NAME,
                password=ADMIN_PASSWORD,
            ),
            is_superuser=True,
        )
        await session.commit()
        print(f"Admin user created: {ADMIN_EMAIL}")


if __name__ == "__main__":
    asyncio.run(seed_admin())
