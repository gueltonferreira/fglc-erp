"""Registo de handlers que executam operações após aprovação."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.approvals import ApprovalRequest

ApprovalHandler = Callable[
    [AsyncSession, ApprovalRequest, UUID],
    Awaitable[dict[str, Any]],
]

_HANDLERS: dict[str, ApprovalHandler] = {}


class HandlerRegistry:
    """Registo global de callables async `(db, request, actor_id) -> dict`."""

    @staticmethod
    def register(operation_code: str, handler: ApprovalHandler) -> None:
        _HANDLERS[operation_code] = handler

    @staticmethod
    def get(operation_code: str) -> ApprovalHandler | None:
        return _HANDLERS.get(operation_code)

    @staticmethod
    def has(operation_code: str) -> bool:
        return operation_code in _HANDLERS

    @staticmethod
    def unregister(operation_code: str) -> None:
        _HANDLERS.pop(operation_code, None)

    @staticmethod
    def clear() -> None:
        _HANDLERS.clear()

    @staticmethod
    def codes() -> list[str]:
        return sorted(_HANDLERS.keys())
