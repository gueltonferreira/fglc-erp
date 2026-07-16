"""Client pack registry for Zentra Platform.

Active client is selected via ``settings.client_id`` (default: ``fglc``).
Each client pack may register optional lifespan hooks without polluting Core.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI

logger = logging.getLogger(__name__)

StartupHook = Callable[[FastAPI], Awaitable[None]]


@dataclass
class ClientPack:
    client_id: str
    display_name: str
    on_startup: StartupHook | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


_PACKS: dict[str, ClientPack] = {}
_LOADED = False


def register_client_pack(pack: ClientPack) -> None:
    _PACKS[pack.client_id] = pack
    logger.debug('Registered client pack: %s', pack.client_id)


def get_active_client_id() -> str:
    from app.core.config import settings

    return (settings.client_id or 'fglc').strip().lower()


def get_client_pack(client_id: str | None = None) -> ClientPack | None:
    cid = (client_id or get_active_client_id()).lower()
    return _PACKS.get(cid)


def load_client_pack() -> ClientPack | None:
    """Import and register the active client pack (idempotent)."""
    global _LOADED
    cid = get_active_client_id()
    if cid not in _PACKS:
        if cid == 'fglc':
            from app.clients.fglc import register as register_fglc

            register_fglc()
        else:
            logger.warning('No client pack implementation for client_id=%s', cid)
    _LOADED = True
    pack = get_client_pack(cid)
    if pack:
        logger.info('Active Zentra client pack: %s (%s)', pack.client_id, pack.display_name)
    return pack


async def run_client_startup(app: FastAPI) -> None:
    pack = load_client_pack()
    if pack is None:
        logger.info('No client pack loaded — skipping client startup hooks')
        return
    if pack.on_startup is None:
        return
    await pack.on_startup(app)
