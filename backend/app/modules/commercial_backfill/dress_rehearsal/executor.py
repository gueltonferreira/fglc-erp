"""Dress-rehearsal executor — thin wrapper over OfficialBackfillRuntime."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.models.tenant import FGLC_TENANT_ID
from app.modules.commercial_backfill.runtime.executor import OfficialBackfillRuntime
from app.modules.commercial_backfill.runtime.safety import RuntimeMode
from app.modules.commercial_backfill.dress_rehearsal.safety import assert_clone_target


class DressRehearsalExecutor:
    """Compat wrapper: same runtime, rehearsal mode, clone target only."""

    def __init__(self, clone_url: str, *, tenant_id: UUID = FGLC_TENANT_ID):
        assert_clone_target(clone_url)
        self._rt = OfficialBackfillRuntime(
            clone_url, mode=RuntimeMode.REHEARSAL, tenant_id=tenant_id
        )
        self.clone_url = clone_url
        self.tenant_id = tenant_id
        self.session_factory = self._rt.session_factory

    async def close(self) -> None:
        await self._rt.close()

    async def null_counts(self) -> dict[str, int]:
        return await self._rt.null_counts()

    async def filled_counts(self) -> dict[str, int]:
        return await self._rt.filled_counts()

    async def apply_steps(
        self,
        *,
        start_index: int = 0,
        end_index: int | None = None,
    ) -> dict[str, Any]:
        return await self._rt.apply_steps(
            start_index=start_index,
            end_index=end_index,
            persist_checkpoints=True,
        )

    async def apply_all(self) -> dict[str, Any]:
        return await self._rt.apply_all()

    async def rollback_all(self) -> dict[str, Any]:
        return await self._rt.rollback_all()

    async def refresh_indexes(self) -> dict[str, Any]:
        return await self._rt.refresh_indexes()

    async def snapshot_baseline(self) -> dict[str, Any]:
        return await self._rt.snapshot_baseline()
