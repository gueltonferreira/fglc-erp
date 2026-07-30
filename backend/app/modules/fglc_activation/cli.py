"""CLI helper for FGLC tenant activation dry-run (Phase 3.1).

Usage:
  cd backend && .venv/bin/python -m app.modules.fglc_activation.cli dry-run
  cd backend && .venv/bin/python -m app.modules.fglc_activation.cli validate
"""

from __future__ import annotations

import asyncio
import json
import sys

from app.core.database import AsyncSessionLocal
from app.modules.fglc_activation.services.activation_service import FglcActivationService


async def _run(cmd: str) -> int:
    async with AsyncSessionLocal() as db:
        if cmd == "dry-run":
            report = await FglcActivationService.dry_run(db)
            await db.rollback()
        elif cmd == "validate":
            report = await FglcActivationService.validate(db)
            await db.rollback()
        else:
            print("Usage: python -m app.modules.fglc_activation.cli [dry-run|validate]", file=sys.stderr)
            return 2
        print(json.dumps(report, indent=2, default=str))
        return 0 if report.get("ok", True) else 1


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dry-run"
    raise SystemExit(asyncio.run(_run(cmd)))


if __name__ == "__main__":
    main()
