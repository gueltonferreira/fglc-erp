from __future__ import annotations

import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant_management_enums import UserStatus


class GlobalUser(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "global_users"
    __table_args__ = (
        sa.UniqueConstraint("email", name="uq_global_users_email"),
        sa.Index("ix_global_users_status_active_not_deleted", "status", "deleted_at"),
        sa.CheckConstraint(
            f"status IN ({', '.join(repr(s.value) for s in UserStatus)})",
            name="ck_global_users_status_valid",
        ),
    )

    email: Mapped[str] = mapped_column(sa.String(255), nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(sa.String(50), nullable=True)

    status: Mapped[str] = mapped_column(
        sa.String(20),
        nullable=False,
        server_default=UserStatus.ACTIVE.value,
    )

    email_verified_at: Mapped[datetime.datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )
    last_login_at: Mapped[datetime.datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )

    failed_login_attempts: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default="0")
    locked_until: Mapped[datetime.datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )
    must_change_password: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("false"))

    # MFA is planned (Phase later). Keep encrypted secret placeholder.
    mfa_enabled: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("false"))
    mfa_secret_enc: Mapped[str | None] = mapped_column(sa.Text, nullable=True)

