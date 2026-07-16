"""Company Configuration service — singleton get/update with secret masking."""

from __future__ import annotations

from copy import deepcopy
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.models.company import CompanySettings
from app.modules.company.constants import (
    SECRET_KEYS,
    SINGLETON_KEY,
    default_company_payload,
)
from app.modules.company.schemas import CompanySettingsResponse, CompanySettingsUpdate


class CompanySettingsError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class CompanySettingsService:
    SCALAR_FIELDS = (
        'legal_name',
        'trade_name',
        'nuit',
        'commercial_registry',
        'industry',
        'founded_year',
        'description',
        'logo_url',
        'favicon_url',
        'primary_color',
        'secondary_color',
        'accent_color',
        'address_line1',
        'address_line2',
        'city',
        'province',
        'postal_code',
        'country',
        'phone',
        'mobile',
        'email',
        'support_email',
        'website',
    )

    JSON_SECTIONS = (
        'banking',
        'financial_defaults',
        'document_numbering',
        'contract_templates',
        'email_config',
        'whatsapp_config',
        'google_maps_config',
        'approval_defaults',
        'backup_settings',
        'security_settings',
    )

    @staticmethod
    async def get_or_create(db: AsyncSession) -> CompanySettings:
        from app.models.tenant import FGLC_TENANT_ID
        from app.platform.tenancy.context import current_tenant_id
        from app.platform.tenancy.service import ensure_default_tenant

        tid = current_tenant_id()
        if tid is None:
            tenant = await ensure_default_tenant(db)
            tid = tenant.id

        result = await db.execute(
            select(CompanySettings).where(
                CompanySettings.tenant_id == tid,
                CompanySettings.deleted_at.is_(None),
            )
        )
        row = result.scalar_one_or_none()
        if row is not None:
            return row

        # Backward-compat: row seeded pre-tenancy may still only match singleton_key.
        legacy = await db.execute(
            select(CompanySettings).where(
                CompanySettings.singleton_key == SINGLETON_KEY,
                CompanySettings.deleted_at.is_(None),
            )
        )
        legacy_row = legacy.scalar_one_or_none()
        if legacy_row is not None and getattr(legacy_row, 'tenant_id', None) in {None, tid, FGLC_TENANT_ID}:
            legacy_row.tenant_id = tid
            await db.flush()
            return legacy_row

        defaults = default_company_payload()
        row = CompanySettings(singleton_key=SINGLETON_KEY, tenant_id=tid, **defaults)
        db.add(row)
        await db.flush()
        return row

    @staticmethod
    async def ensure_seeded(db: AsyncSession) -> CompanySettings:
        return await CompanySettingsService.get_or_create(db)

    @staticmethod
    def mask_secrets(data: dict[str, Any] | list | None) -> dict[str, Any] | list | None:
        if data is None:
            return None
        if isinstance(data, list):
            return [CompanySettingsService.mask_secrets(item) if isinstance(item, dict) else item for item in data]
        if not isinstance(data, dict):
            return data
        masked: dict[str, Any] = {}
        for key, value in data.items():
            if key.lower() in SECRET_KEYS or key.lower().endswith('_password') or key.lower().endswith('_token') or key.lower().endswith('_key'):
                if value:
                    masked[key] = '********'
                    masked[f'{key}_configured'] = True
                else:
                    masked[key] = ''
                    masked[f'{key}_configured'] = False
            elif isinstance(value, dict):
                masked[key] = CompanySettingsService.mask_secrets(value)
            else:
                masked[key] = value
        return masked

    @staticmethod
    def merge_secrets(
        existing: dict[str, Any] | None,
        incoming: dict[str, Any],
    ) -> dict[str, Any]:
        """Keep previous secret values when incoming is empty, blank, or masked."""
        base = deepcopy(existing or {})
        for key, value in incoming.items():
            is_secret = (
                key.lower() in SECRET_KEYS
                or key.lower().endswith('_password')
                or key.lower().endswith('_token')
                or (key.lower().endswith('_key') and key.lower() != 'map_id')
            )
            if is_secret:
                if value in (None, '', '********') or str(value).startswith('****'):
                    continue  # keep existing
                base[key] = value
            elif isinstance(value, dict) and isinstance(base.get(key), dict):
                base[key] = CompanySettingsService.merge_secrets(base.get(key), value)
            else:
                base[key] = value
        return base

    @staticmethod
    def to_response(row: CompanySettings) -> CompanySettingsResponse:
        payload = {
            'id': row.id,
            'legal_name': row.legal_name,
            'trade_name': row.trade_name,
            'nuit': row.nuit,
            'commercial_registry': row.commercial_registry,
            'industry': row.industry,
            'founded_year': row.founded_year,
            'description': row.description,
            'logo_url': row.logo_url,
            'favicon_url': row.favicon_url,
            'primary_color': row.primary_color,
            'secondary_color': row.secondary_color,
            'accent_color': row.accent_color,
            'address_line1': row.address_line1,
            'address_line2': row.address_line2,
            'city': row.city,
            'province': row.province,
            'postal_code': row.postal_code,
            'country': row.country,
            'phone': row.phone,
            'mobile': row.mobile,
            'email': row.email,
            'support_email': row.support_email,
            'website': row.website,
            'banking': row.banking,
            'financial_defaults': row.financial_defaults,
            'document_numbering': row.document_numbering,
            'contract_templates': row.contract_templates,
            'email_config': CompanySettingsService.mask_secrets(row.email_config),
            'whatsapp_config': CompanySettingsService.mask_secrets(row.whatsapp_config),
            'google_maps_config': CompanySettingsService.mask_secrets(row.google_maps_config),
            'approval_defaults': row.approval_defaults,
            'backup_settings': row.backup_settings,
            'security_settings': row.security_settings,
            'is_active': row.is_active,
            'updated_by_id': row.updated_by_id,
            'created_at': row.created_at,
            'updated_at': row.updated_at,
        }
        return CompanySettingsResponse.model_validate(payload)

    @staticmethod
    def _validate_financial(data: dict[str, Any]) -> None:
        if 'late_penalty_rate' in data:
            rate = float(data['late_penalty_rate'])
            if rate < 0 or rate > 1:
                raise CompanySettingsError('late_penalty_rate deve estar entre 0 e 1')
        if 'max_installment_months' in data and int(data['max_installment_months']) < 1:
            raise CompanySettingsError('max_installment_months deve ser ≥ 1')
        if 'min_installment_months' in data and int(data['min_installment_months']) < 1:
            raise CompanySettingsError('min_installment_months deve ser ≥ 1')

    @staticmethod
    def _validate_security(data: dict[str, Any]) -> None:
        if 'max_failed_login_attempts' in data and int(data['max_failed_login_attempts']) < 1:
            raise CompanySettingsError('max_failed_login_attempts deve ser ≥ 1')
        if 'max_upload_size_mb' in data and int(data['max_upload_size_mb']) < 1:
            raise CompanySettingsError('max_upload_size_mb deve ser ≥ 1')
        if 'password_min_length' in data and int(data['password_min_length']) < 6:
            raise CompanySettingsError('password_min_length deve ser ≥ 6')

    @staticmethod
    async def update(
        db: AsyncSession,
        payload: CompanySettingsUpdate,
        *,
        user_id: UUID | None,
    ) -> CompanySettings:
        row = await CompanySettingsService.get_or_create(db)
        data = payload.model_dump(exclude_unset=True)
        old_snapshot = {
            'legal_name': row.legal_name,
            'nuit': row.nuit,
            'trade_name': row.trade_name,
        }

        for field in CompanySettingsService.SCALAR_FIELDS:
            if field in data:
                setattr(row, field, data[field])

        for section in CompanySettingsService.JSON_SECTIONS:
            if section not in data or data[section] is None:
                continue
            incoming = data[section]
            if section == 'banking':
                if not isinstance(incoming, list):
                    raise CompanySettingsError('banking deve ser uma lista de contas')
                normalized = []
                for item in incoming:
                    if hasattr(item, 'model_dump'):
                        normalized.append(item.model_dump())
                    else:
                        normalized.append(dict(item))
                defaults = [b for b in normalized if b.get('is_default')]
                if len(defaults) > 1:
                    raise CompanySettingsError('Apenas uma conta bancária pode ser padrão')
                row.banking = normalized
                continue

            if not isinstance(incoming, dict):
                raise CompanySettingsError(f'{section} deve ser um objecto JSON')

            if section == 'financial_defaults':
                CompanySettingsService._validate_financial(incoming)
            if section == 'security_settings':
                CompanySettingsService._validate_security(incoming)

            existing = getattr(row, section) or {}
            if section in {'email_config', 'whatsapp_config', 'google_maps_config'}:
                setattr(
                    row,
                    section,
                    CompanySettingsService.merge_secrets(
                        existing if isinstance(existing, dict) else {},
                        incoming,
                    ),
                )
            else:
                merged = deepcopy(existing) if isinstance(existing, dict) else {}
                merged.update(incoming)
                setattr(row, section, merged)

        row.updated_by_id = user_id
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='company_settings.update',
            entity_name='company_settings',
            entity_id=row.id,
            old_values=old_snapshot,
            new_values={
                'legal_name': row.legal_name,
                'nuit': row.nuit,
                'trade_name': row.trade_name,
                'sections': [s for s in CompanySettingsService.JSON_SECTIONS if s in data],
            },
        )
        return row

    @staticmethod
    async def update_section(
        db: AsyncSession,
        section: str,
        data: dict[str, Any],
        *,
        user_id: UUID | None,
    ) -> CompanySettings:
        if section not in CompanySettingsService.JSON_SECTIONS:
            raise CompanySettingsError(f'Secção inválida: {section}', status_code=404)
        update_payload = CompanySettingsUpdate(**{section: data})
        return await CompanySettingsService.update(db, update_payload, user_id=user_id)
