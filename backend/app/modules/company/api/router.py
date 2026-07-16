"""Company Configuration API — prefix `/company-settings`."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.company.schemas import (
    CompanyBrandingPublicResponse,
    CompanySettingsResponse,
    CompanySettingsSectionUpdate,
    CompanySettingsUpdate,
)
from app.modules.company.services.company_settings_service import (
    CompanySettingsError,
    CompanySettingsService,
)

router = APIRouter(prefix='/company-settings', tags=['Configuração da Empresa'])

_SECTION_PATHS = {
    'banking',
    'financial-defaults',
    'document-numbering',
    'contract-templates',
    'email',
    'whatsapp',
    'google-maps',
    'approval-defaults',
    'backup',
    'security',
}

_SECTION_MAP = {
    'banking': 'banking',
    'financial-defaults': 'financial_defaults',
    'document-numbering': 'document_numbering',
    'contract-templates': 'contract_templates',
    'email': 'email_config',
    'whatsapp': 'whatsapp_config',
    'google-maps': 'google_maps_config',
    'approval-defaults': 'approval_defaults',
    'backup': 'backup_settings',
    'security': 'security_settings',
}


def _http(exc: CompanySettingsError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get('/public', response_model=CompanyBrandingPublicResponse)
async def get_public_branding(db: AsyncSession = Depends(get_db)):
    """Branding público (login) — sem autenticação / sem segredos."""
    row = await CompanySettingsService.get_or_create(db)
    await db.commit()
    return CompanyBrandingPublicResponse(
        legal_name=row.legal_name,
        trade_name=row.trade_name,
        logo_url=row.logo_url,
        favicon_url=row.favicon_url,
        primary_color=row.primary_color,
        secondary_color=row.secondary_color,
        accent_color=row.accent_color,
        phone=row.phone,
        email=row.email,
        website=row.website,
        country=row.country,
    )


@router.get('', response_model=CompanySettingsResponse)
async def get_company_settings(
    auth=Depends(require_permission(PermissionCode.SETTINGS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    row = await CompanySettingsService.get_or_create(db)
    await db.commit()
    return CompanySettingsService.to_response(row)


@router.put('', response_model=CompanySettingsResponse)
async def update_company_settings(
    body: CompanySettingsUpdate,
    auth=Depends(require_permission(PermissionCode.SETTINGS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        row = await CompanySettingsService.update(db, body, user_id=auth.user.id)
        await db.commit()
        refreshed = await CompanySettingsService.get_or_create(db)
        return CompanySettingsService.to_response(refreshed)
    except CompanySettingsError as exc:
        await db.rollback()
        raise _http(exc) from exc
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch('/sections/{section}', response_model=CompanySettingsResponse)
async def update_company_section(
    section: str,
    body: CompanySettingsSectionUpdate,
    auth=Depends(require_permission(PermissionCode.SETTINGS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    if section not in _SECTION_PATHS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Secção desconhecida. Use: {", ".join(sorted(_SECTION_PATHS))}',
        )
    try:
        row = await CompanySettingsService.update_section(
            db,
            _SECTION_MAP[section],
            body.data,
            user_id=auth.user.id,
        )
        await db.commit()
        return CompanySettingsService.to_response(row)
    except CompanySettingsError as exc:
        await db.rollback()
        raise _http(exc) from exc
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
