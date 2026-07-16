"""FGLC — Zentra client configuration pack."""

from __future__ import annotations

from app.clients.fglc.branding import (  # noqa: F401
    COMPANY_EMAIL,
    COMPANY_LEGAL_NAME,
    COMPANY_TRADE_NAME,
    DEFAULT_EMAIL_FROM_NAME,
    PROTECTED_USER_EMAILS,
    company_identity_defaults,
)
from app.clients.fglc.lifespan import on_startup_early
from app.platform.plugins import ExtensionPoint, register_hook
from app.platform.registry import ClientPack, register_client_pack

CLIENT_ID = 'fglc'
DISPLAY_NAME = 'FGLC ERP'


def _branding_defaults() -> dict:
    return company_identity_defaults()


def register() -> None:
    register_client_pack(
        ClientPack(
            client_id=CLIENT_ID,
            display_name=DISPLAY_NAME,
            on_startup=None,
            metadata={},
        )
    )
    register_hook(
        ExtensionPoint.BRANDING_DEFAULTS,
        _branding_defaults,
        owner='clients.fglc',
    )
    register_hook(
        ExtensionPoint.STARTUP_EARLY,
        on_startup_early,
        owner='clients.fglc.vila_cumbula',
    )
