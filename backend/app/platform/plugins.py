"""Extension points and plugin architecture for Zentra Platform.

Client packs and vertical modules register hooks against named extension
points. Core never hard-codes client behaviour beyond the registry.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from enum import StrEnum
from typing import Any

logger = logging.getLogger(__name__)

Hook = Callable[..., Any] | Callable[..., Awaitable[Any]]


class ExtensionPoint(StrEnum):
    STARTUP_EARLY = 'startup_early'
    STARTUP = 'startup'
    BRANDING_DEFAULTS = 'branding_defaults'
    SEED_CONFIG = 'seed_config'
    REGISTER_ROUTES = 'register_routes'
    TENANT_PROVISIONED = 'tenant_provisioned'


_HOOKS: dict[str, list[tuple[str, Hook]]] = defaultdict(list)


def register_hook(point: ExtensionPoint | str, hook: Hook, *, owner: str) -> None:
    key = str(point)
    _HOOKS[key].append((owner, hook))
    logger.debug('Registered hook %s owned by %s', key, owner)


def clear_hooks(point: ExtensionPoint | str | None = None) -> None:
    if point is None:
        _HOOKS.clear()
        return
    _HOOKS.pop(str(point), None)


def list_hooks(point: ExtensionPoint | str | None = None) -> dict[str, list[str]]:
    if point is not None:
        key = str(point)
        return {key: [owner for owner, _ in _HOOKS.get(key, [])]}
    return {key: [owner for owner, _ in hooks] for key, hooks in _HOOKS.items()}


async def invoke_hooks(point: ExtensionPoint | str, *args: Any, **kwargs: Any) -> list[Any]:
    key = str(point)
    results: list[Any] = []
    for owner, hook in list(_HOOKS.get(key, [])):
        try:
            result = hook(*args, **kwargs)
            if hasattr(result, '__await__'):
                result = await result  # type: ignore[misc]
            results.append(result)
        except Exception:
            logger.exception('Extension hook failed point=%s owner=%s', key, owner)
            raise
    return results


def invoke_hooks_sync(point: ExtensionPoint | str, *args: Any, **kwargs: Any) -> list[Any]:
    key = str(point)
    results: list[Any] = []
    for owner, hook in list(_HOOKS.get(key, [])):
        results.append(hook(*args, **kwargs))
    return results
