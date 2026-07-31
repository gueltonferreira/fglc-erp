"""Smoke test: dress rehearsal safety refuses protected DB names."""

from __future__ import annotations

import pytest

from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError
from app.modules.commercial_backfill.dress_rehearsal.safety import assert_clone_target


def test_refuse_protected_database():
    with pytest.raises(ApplyNotAllowedError):
        assert_clone_target("postgresql+asyncpg://fglc:x@localhost:5432/fglc_erp")


def test_accept_dress_suffix():
    assert assert_clone_target("postgresql+asyncpg://fglc:x@localhost:5432/fglc_erp_dress_rehearsal") == (
        "fglc_erp_dress_rehearsal"
    )
