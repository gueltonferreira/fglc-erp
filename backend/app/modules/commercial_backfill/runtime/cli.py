"""Official production Apply runtime CLI.

Entrypoint único do Runbook:
  python -m app.modules.commercial_backfill.runtime.cli <command>

Commands:
  status | confirm | apply | pause | resume | rollback | steps
"""

from __future__ import annotations

import asyncio
import json
import sys

from app.core.config import settings
from app.modules.commercial_backfill.apply.controlled_constants import (
    DUAL_CONFIRM_PHRASE,
    DUAL_CONFIRM_PHRASE_2,
)
from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError
from app.modules.commercial_backfill.runtime.apply_sql import APPLY_STEPS
from app.modules.commercial_backfill.runtime.controller import OfficialRuntimeController
from app.modules.commercial_backfill.runtime.safety import RuntimeMode


def _print(obj: object) -> None:
    print(json.dumps(obj, indent=2, default=str))


def _arg(i: int, default: str | None = None) -> str | None:
    return sys.argv[i] if len(sys.argv) > i else default


def _mode(raw: str | None) -> RuntimeMode:
    text = (raw or "production").strip().lower()
    if text in {"rehearsal", "dress", "clone"}:
        return RuntimeMode.REHEARSAL
    return RuntimeMode.PRODUCTION


async def _run(cmd: str) -> int:
    if cmd == "status":
        _print(OfficialRuntimeController.status())
        return 0
    if cmd == "steps":
        _print(
            {
                "runtime": OfficialRuntimeController.RUNTIME_NAME,
                "total": len(APPLY_STEPS),
                "tables": [s["table"] for s in APPLY_STEPS],
            }
        )
        return 0
    if cmd == "confirm":
        phrase = _arg(2) or DUAL_CONFIRM_PHRASE
        phrase2 = _arg(3) or DUAL_CONFIRM_PHRASE_2
        operator = _arg(4) or "cli"
        mode = _mode(_arg(5))
        try:
            _print(
                OfficialRuntimeController.confirm(
                    phrase=phrase, phrase_2=phrase2, operator=operator, mode=mode.value
                )
            )
            return 0
        except ApplyNotAllowedError as exc:
            _print({"ok": False, "error": str(exc)})
            return 1
    if cmd == "pause":
        try:
            _print(OfficialRuntimeController.pause())
            return 0
        except ApplyNotAllowedError as exc:
            _print({"ok": False, "error": str(exc)})
            return 1

    mode = _mode(_arg(2))
    # Optional explicit URL as 3rd arg (rehearsal clone). Default = settings.database_url
    url = _arg(3) or settings.database_url
    try:
        if cmd == "apply":
            report = await OfficialRuntimeController.apply(database_url=url, mode=mode)
        elif cmd == "resume":
            report = await OfficialRuntimeController.resume(database_url=url, mode=mode)
        elif cmd == "rollback":
            reason = _arg(4) or "cli_rollback"
            report = await OfficialRuntimeController.rollback(
                database_url=url, mode=mode, reason=reason
            )
        else:
            print(
                "Usage: python -m app.modules.commercial_backfill.runtime.cli "
                "[status|confirm|apply|pause|resume|rollback|steps] "
                "[production|rehearsal] [database_url]",
                file=sys.stderr,
            )
            return 2
    except ApplyNotAllowedError as exc:
        _print({"ok": False, "error": str(exc), "apply_blocked": True})
        return 1
    _print(report)
    return 0 if report.get("ok", True) else 1


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    raise SystemExit(asyncio.run(_run(cmd)))


if __name__ == "__main__":
    main()
