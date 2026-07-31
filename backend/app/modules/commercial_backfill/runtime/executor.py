"""Official Apply / Rollback / Resume executor (single runtime)."""

from __future__ import annotations

import datetime
import time
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models.tenant import FGLC_TENANT_ID
from app.modules.commercial_backfill.runtime.apply_sql import APPLY_STEPS, ROLLBACK_TABLES
from app.modules.commercial_backfill.runtime.checkpoints import RuntimeCheckpointStore
from app.modules.commercial_backfill.runtime.safety import RuntimeMode, assert_runtime_target


class OfficialBackfillRuntime:
    """Único runtime oficial de Apply / Rollback / Resume / Checkpoints."""

    def __init__(
        self,
        database_url: str,
        *,
        mode: RuntimeMode,
        tenant_id: UUID = FGLC_TENANT_ID,
    ):
        self.mode = mode
        self.database_url = database_url
        self.database_name = assert_runtime_target(database_url, mode=mode)
        self.tenant_id = tenant_id
        self.engine = create_async_engine(database_url, pool_pre_ping=True)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def close(self) -> None:
        await self.engine.dispose()

    async def null_counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        async with self.session_factory() as db:
            for table in ROLLBACK_TABLES:
                n = (
                    await db.execute(
                        text(f"SELECT COUNT(*) FROM {table} WHERE tenant_id IS NULL")
                    )
                ).scalar_one()
                out[table] = int(n)
            await db.rollback()
        return out

    async def filled_counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        async with self.session_factory() as db:
            for table in ROLLBACK_TABLES:
                n = (
                    await db.execute(
                        text(f"SELECT COUNT(*) FROM {table} WHERE tenant_id IS NOT NULL")
                    )
                ).scalar_one()
                out[table] = int(n)
            await db.rollback()
        return out

    async def apply_steps(
        self,
        *,
        start_index: int = 0,
        end_index: int | None = None,
        persist_checkpoints: bool = True,
    ) -> dict[str, Any]:
        assert_runtime_target(self.database_url, mode=self.mode)
        steps = APPLY_STEPS[start_index:end_index]
        started = time.perf_counter()
        results: list[dict[str, Any]] = []
        async with self.session_factory() as db:
            for i, step in enumerate(steps):
                idx = start_index + i
                # Honor pause signal
                cp = RuntimeCheckpointStore.load()
                if cp.get("state") == "paused":
                    break
                before = (
                    await db.execute(
                        text(f"SELECT COUNT(*) FROM {step['table']} WHERE tenant_id IS NULL")
                    )
                ).scalar_one()
                result = await db.execute(text(step["sql"]), {"tid": self.tenant_id})
                await db.commit()
                after = (
                    await db.execute(
                        text(f"SELECT COUNT(*) FROM {step['table']} WHERE tenant_id IS NULL")
                    )
                ).scalar_one()
                results.append(
                    {
                        "index": idx,
                        "table": step["table"],
                        "null_before": int(before),
                        "null_after": int(after),
                        "filled_delta": int(before) - int(after),
                        "rowcount": result.rowcount,
                    }
                )
                if persist_checkpoints:
                    RuntimeCheckpointStore.mark_step_complete(idx, table=step["table"])
        return {
            "ok": True,
            "runtime": "OfficialBackfillRuntime",
            "mode": self.mode.value,
            "database": self.database_name,
            "steps": results,
            "steps_run": len(results),
            "elapsed_ms": int((time.perf_counter() - started) * 1000),
            "start_index": start_index,
            "end_index": start_index + len(results),
            "checkpoint": RuntimeCheckpointStore.status(),
        }

    async def apply_all(self) -> dict[str, Any]:
        return await self.apply_steps(start_index=0, end_index=None)

    async def resume(self) -> dict[str, Any]:
        assert_runtime_target(self.database_url, mode=self.mode)
        cp = RuntimeCheckpointStore.load()
        start = int(cp.get("next_step_index") or 0)
        RuntimeCheckpointStore.save(
            {
                **cp,
                "state": "running",
                "mode": self.mode.value,
                "database": self.database_name,
            }
        )
        return await self.apply_steps(start_index=start, end_index=None)

    async def rollback_all(self) -> dict[str, Any]:
        assert_runtime_target(self.database_url, mode=self.mode)
        started = time.perf_counter()
        cleared: list[dict[str, Any]] = []
        async with self.session_factory() as db:
            for table in reversed(ROLLBACK_TABLES):
                before = (
                    await db.execute(
                        text(f"SELECT COUNT(*) FROM {table} WHERE tenant_id IS NOT NULL")
                    )
                ).scalar_one()
                await db.execute(
                    text(f"UPDATE {table} SET tenant_id = NULL WHERE tenant_id IS NOT NULL")
                )
                await db.commit()
                after = (
                    await db.execute(
                        text(f"SELECT COUNT(*) FROM {table} WHERE tenant_id IS NOT NULL")
                    )
                ).scalar_one()
                cleared.append(
                    {
                        "table": table,
                        "cleared": int(before) - int(after),
                        "remaining_filled": int(after),
                    }
                )
        RuntimeCheckpointStore.save(
            {
                "state": "rolled_back",
                "next_step_index": 0,
                "completed_steps": [],
                "confirmed": False,
                "mode": self.mode.value,
                "database": self.database_name,
            }
        )
        return {
            "ok": all(c["remaining_filled"] == 0 for c in cleared),
            "runtime": "OfficialBackfillRuntime",
            "mode": self.mode.value,
            "tables": cleared,
            "elapsed_ms": int((time.perf_counter() - started) * 1000),
            "checkpoint": RuntimeCheckpointStore.status(),
        }

    async def refresh_indexes(self) -> dict[str, Any]:
        assert_runtime_target(self.database_url, mode=self.mode)
        async with self.session_factory() as db:
            await db.execute(text("ANALYZE"))
            await db.commit()
        return {"ok": True, "action": "ANALYZE"}

    async def snapshot_baseline(self) -> dict[str, Any]:
        async with self.session_factory() as db:
            paid = (
                await db.execute(text("SELECT COALESCE(SUM(amount_paid),0) FROM payments"))
            ).scalar_one()
            users = (await db.execute(text("SELECT COUNT(*) FROM users"))).scalar_one()
            pw = (
                await db.execute(
                    text(
                        """
                        SELECT md5(COALESCE(string_agg(id::text || ':' || COALESCE(hashed_password,''), '|' ORDER BY id), ''))
                        FROM users
                        """
                    )
                )
            ).scalar_one()
            docs = (await db.execute(text("SELECT COUNT(*) FROM documents"))).scalar_one()
            contracts = (await db.execute(text("SELECT COUNT(*) FROM contracts"))).scalar_one()
            receipts = (await db.execute(text("SELECT COUNT(*) FROM receipts"))).scalar_one()
            await db.rollback()
        return {
            "amount_paid_sum": str(paid),
            "users": int(users),
            "password_fingerprint": str(pw),
            "documents": int(docs),
            "contracts": int(contracts),
            "receipts": int(receipts),
            "captured_at": datetime.datetime.now(datetime.UTC).isoformat(),
        }
