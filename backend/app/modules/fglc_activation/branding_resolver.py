"""Branding resolution: Tenant → TenantBranding → company_settings → safe defaults."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.fglc.branding import PRIMARY_COLOR, SECONDARY_COLOR, company_identity_defaults
from app.models.company import CompanySettings
from app.models.tenant import FGLC_TENANT_ID, FGLC_TENANT_SLUG
from app.models.tenant_branding import TenantBranding

# Platform / Zentra branding — never applied to FGLC login.
ZENTRA_BRANDING = {
    "scope": "platform",
    "product_name": "Zentra",
    "primary_color": "#0F172A",
    "secondary_color": "#38BDF8",
    "accent_color": None,
    "logo_url": None,
    "favicon_url": None,
    "support_email": "support@zentra.io",
    "footer_text": "Zentra Platform",
    "login_background_url": None,
}


def _safe_url(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip()
    if not text:
        return None
    if text.startswith("/") or text.startswith("https://") or text.startswith("http://"):
        return text
    return None


async def resolve_branding(
    db: AsyncSession,
    *,
    tenant_id: UUID | None = None,
    slug: str | None = None,
    scope: str = "tenant",
) -> dict:
    """Resolve branding without mutating data. Never leaks secrets."""
    if scope == "platform" or (slug and slug.lower() == "zentra"):
        return dict(ZENTRA_BRANDING)

    tid = tenant_id or FGLC_TENANT_ID
    identity = company_identity_defaults()

    # 1) TenantBranding
    branding = (
        await db.execute(
            select(TenantBranding).where(
                TenantBranding.tenant_id == tid,
                TenantBranding.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if branding is not None:
        return {
            "scope": "tenant",
            "tenant_id": str(tid),
            "slug": slug or FGLC_TENANT_SLUG,
            "source": "tenant_branding",
            "product_name": branding.product_name or identity.get("trade_name") or "FGLC ERP",
            "primary_color": branding.primary_color or PRIMARY_COLOR,
            "secondary_color": branding.secondary_color or SECONDARY_COLOR,
            "accent_color": branding.accent_color,
            "logo_url": _safe_url(branding.logo_url),
            "favicon_url": _safe_url(branding.favicon_url),
            "support_email": branding.support_email or identity.get("email"),
            "footer_text": branding.footer_text or identity.get("legal_name"),
            "login_background_url": _safe_url(branding.login_background_url),
        }

    # 2) Legacy company_settings (FGLC pack — preserve FGLC identity, overlay assets)
    company = (
        await db.execute(
            select(CompanySettings).where(
                CompanySettings.tenant_id == tid,
                CompanySettings.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if company is not None:
        # Prefer canonical FGLC identity for names/colors so test pollution or
        # temporary trade_name overrides cannot replace FGLC branding.
        trade = getattr(company, "trade_name", None) or ""
        legal = getattr(company, "legal_name", None) or ""
        product_name = (
            trade
            if "FGLC" in trade.upper()
            else (identity.get("trade_name") or "FGLC ERP")
        )
        footer = (
            legal
            if "FGLC" in legal.upper()
            else (identity.get("legal_name") or "FGLC Grupo")
        )
        return {
            "scope": "tenant",
            "tenant_id": str(tid),
            "slug": slug or FGLC_TENANT_SLUG,
            "source": "company_settings",
            "product_name": product_name,
            "primary_color": getattr(company, "primary_color", None) or PRIMARY_COLOR,
            "secondary_color": getattr(company, "secondary_color", None) or SECONDARY_COLOR,
            "accent_color": getattr(company, "accent_color", None),
            "logo_url": _safe_url(getattr(company, "logo_url", None)),
            "favicon_url": _safe_url(getattr(company, "favicon_url", None)),
            "support_email": getattr(company, "support_email", None) or identity.get("email"),
            "footer_text": footer,
            "login_background_url": None,
        }

    # 3) Safe FGLC defaults
    return {
        "scope": "tenant",
        "tenant_id": str(tid),
        "slug": slug or FGLC_TENANT_SLUG,
        "source": "fglc_defaults",
        "product_name": identity.get("trade_name") or "FGLC ERP",
        "primary_color": PRIMARY_COLOR,
        "secondary_color": SECONDARY_COLOR,
        "accent_color": None,
        "logo_url": None,
        "favicon_url": None,
        "support_email": identity.get("email"),
        "footer_text": identity.get("legal_name"),
        "login_background_url": None,
    }
