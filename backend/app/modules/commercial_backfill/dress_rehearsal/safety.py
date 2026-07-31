"""Safety gates — dress rehearsal must never touch protected/production DBs."""

from __future__ import annotations

from urllib.parse import urlparse
import re

from app.modules.commercial_backfill.dress_rehearsal.constants import (
    DRESS_DB_SUFFIX,
    PROTECTED_SOURCE_NAMES,
)
from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError


def database_name_from_url(url: str) -> str:
    normalized = re.sub(r"\+asyncpg", "", url or "", count=1)
    parsed = urlparse(normalized)
    path = (parsed.path or "").lstrip("/")
    return path.split("?")[0].split("/")[0]


def assert_clone_target(url: str) -> str:
    name = database_name_from_url(url)
    if not name:
        raise ApplyNotAllowedError("Dress rehearsal: empty database name")
    if name in PROTECTED_SOURCE_NAMES:
        raise ApplyNotAllowedError(
            f"Dress rehearsal REFUSES to mutate protected database '{name}'"
        )
    if not name.endswith(DRESS_DB_SUFFIX):
        raise ApplyNotAllowedError(
            f"Dress rehearsal target must end with '{DRESS_DB_SUFFIX}', got '{name}'"
        )
    return name


def assert_source_is_not_remote_prod(url: str) -> str:
    """Allow local/dev source clone; still never write to it during apply."""
    name = database_name_from_url(url)
    if name.endswith(DRESS_DB_SUFFIX):
        raise ApplyNotAllowedError("Source cannot be the dress-rehearsal database")
    return name
