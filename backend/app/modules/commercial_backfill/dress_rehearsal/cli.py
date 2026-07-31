"""CLI: python -m app.modules.commercial_backfill.dress_rehearsal.cli"""

from __future__ import annotations

import asyncio
import json
import sys

from app.modules.commercial_backfill.dress_rehearsal.orchestrator import run_dress_rehearsal


def main() -> None:
    report = asyncio.run(run_dress_rehearsal())
    print(json.dumps(report.get("results") or report, indent=2, default=str))
    print(json.dumps({"report_path": report.get("report_path"), "migration": report.get("migration")}, indent=2))
    raise SystemExit(0 if report.get("ok") else 1)


if __name__ == "__main__":
    main()
