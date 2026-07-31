"""Official commercial backfill runtime — single Apply/Rollback/Resume path."""

from __future__ import annotations

import re
from enum import StrEnum
from urllib.parse import urlparse

from app.core import tenant_flags
from app.modules.commercial_backfill.apply.go_nogo_gate import GoNoGoGate
from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError

DRESS_DB_SUFFIX = "_dress_rehearsal"
PROTECTED_FROM_REHEARSAL = frozenset({"fglc_erp", "fglc", "postgres"})


class RuntimeMode(StrEnum):
    REHEARSAL = "rehearsal"  # clone only
    PRODUCTION = "production"  # official DB after gates + unlock


def database_name_from_url(url: str) -> str:
    normalized = re.sub(r"\+asyncpg", "", url or "", count=1)
    parsed = urlparse(normalized)
    path = (parsed.path or "").lstrip("/")
    return path.split("?")[0].split("/")[0]


def assert_runtime_target(url: str, *, mode: RuntimeMode) -> str:
    name = database_name_from_url(url)
    if not name:
        raise ApplyNotAllowedError("Runtime: empty database name")

    if mode == RuntimeMode.REHEARSAL:
        if name in PROTECTED_FROM_REHEARSAL:
            raise ApplyNotAllowedError(
                f"Rehearsal REFUSES protected database '{name}'"
            )
        if not name.endswith(DRESS_DB_SUFFIX):
            raise ApplyNotAllowedError(
                f"Rehearsal target must end with '{DRESS_DB_SUFFIX}', got '{name}'"
            )
        return name

    if mode == RuntimeMode.PRODUCTION:
        if name.endswith(DRESS_DB_SUFFIX):
            raise ApplyNotAllowedError(
                "Production runtime must not target a dress-rehearsal database"
            )
        # Production writes require operational unlock + GO
        if tenant_flags.enforcement_mode() != "off":
            raise ApplyNotAllowedError("TENANT_ENFORCEMENT must be OFF during Apply")
        if not tenant_flags.commercial_backfill_allow_apply():
            raise ApplyNotAllowedError(
                "COMMERCIAL_BACKFILL_ALLOW_APPLY must be true for production Apply"
            )
        if not tenant_flags.commercial_backfill_backup_certified():
            raise ApplyNotAllowedError("Backup not certified")
        if not tenant_flags.commercial_backfill_staging_window_approved():
            raise ApplyNotAllowedError("Staging/maintenance window not approved")
        decision = (GoNoGoGate.latest() or {}).get("decision")
        if decision != "GO":
            raise ApplyNotAllowedError(
                f"GO/NO-GO decision must be GO before production Apply (got {decision})"
            )
        return name

    raise ApplyNotAllowedError(f"Unknown runtime mode: {mode}")
