"""Zentra Platform — Business Invariants engine.

Impossible business states must never exist. All critical mutations call
``InvariantEngine.assert_operation`` *before* changing durable state.

Client packs (e.g. FGLC) register domain checks; the engine itself is generic.
"""

from __future__ import annotations

from app.platform.invariants.engine import InvariantEngine
from app.platform.invariants.exceptions import BusinessInvariantError
from app.platform.invariants.operations import InvariantOperation

__all__ = [
    'BusinessInvariantError',
    'InvariantEngine',
    'InvariantOperation',
]
