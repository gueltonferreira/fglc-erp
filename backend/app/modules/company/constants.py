"""Company Configuration module — defaults, masks, validation constants."""

from __future__ import annotations

from copy import deepcopy

from app.core.locale import DEFAULT_CURRENCY_CODE
from app.core.uam_constants import ACCOUNT_LOCKOUT_DURATION, MAX_FAILED_LOGIN_ATTEMPTS
from app.modules.finance.constants import LATE_PENALTY_RATE

SINGLETON_KEY = 'default'

SECRET_KEYS = frozenset({
    'password',
    'smtp_password',
    'api_token',
    'api_key',
    'secret',
    'access_token',
    'private_key',
})

DEFAULT_FINANCIAL = {
    'currency_code': DEFAULT_CURRENCY_CODE,
    'currency_symbol': 'Mt',
    'late_penalty_rate': float(LATE_PENALTY_RATE),
    'max_installment_months': 6,
    'min_installment_months': 1,
    'reservation_alert_days': 15,
    'interest_type': 'none',
}

DEFAULT_DOCUMENT_NUMBERING = {
    'client': {'prefix': 'CLI', 'include_year': False, 'padding': 4},
    'contract': {'prefix': 'CT', 'include_year': True, 'padding': 4},
    'receipt': {'prefix': 'RC', 'include_year': True, 'padding': 4},
    'payment': {'prefix': 'PG', 'include_year': True, 'padding': 4},
    'reservation': {'prefix': 'RES', 'include_year': False, 'padding': 4},
    'approval': {'prefix': 'APR', 'include_year': True, 'padding': 4},
    'post_sale_receipt': {'prefix': 'RS', 'include_year': True, 'padding': 4},
}

DEFAULT_CONTRACT_TEMPLATES = {
    'header_html': '',
    'footer_html': '',
    'default_body': (
        'Contrato de compra e venda de lote celebrado entre '
        '{{company_name}} e {{client_name}}.'
    ),
    'clauses': [],
}

DEFAULT_EMAIL = {
    'enabled': False,
    'host': '',
    'port': 587,
    'username': '',
    'password': '',
    'from_email': '',
    'from_name': 'FGLC ERP',  # overridden by client branding in default_company_payload
    'use_tls': True,
}

DEFAULT_WHATSAPP = {
    'enabled': False,
    'provider': 'meta',
    'api_url': '',
    'api_token': '',
    'phone_number_id': '',
    'default_from': '',
}

DEFAULT_GOOGLE_MAPS = {
    'api_key': '',
    'map_id': '',
    'default_center_lat': -25.9692,
    'default_center_lng': 32.5732,
    'default_zoom': 14,
}

DEFAULT_APPROVAL = {
    'default_sla_minutes': 240,
    'default_mode': 'sequential',
    'require_discount_approval_pct': 10,
    'auto_execute': True,
    'process_sla_cron_hint': '0 * * * *',
}

DEFAULT_BACKUP = {
    'enabled': False,
    'frequency': 'daily',
    'retention_days': 30,
    'storage_path': 'backups',
    'notify_email': '',
}

DEFAULT_SECURITY = {
    'max_failed_login_attempts': MAX_FAILED_LOGIN_ATTEMPTS,
    'lockout_minutes': int(ACCOUNT_LOCKOUT_DURATION.total_seconds() // 60),
    'session_timeout_minutes': 30,
    'password_min_length': 8,
    'require_password_change_days': 90,
    'max_upload_size_mb': 10,
}


def default_company_payload() -> dict:
    # Identity / branding is owned by the active Zentra client pack (FGLC).
    from app.clients.fglc.branding import (
        DEFAULT_EMAIL_FROM_NAME,
        DEFAULT_MAP_CENTER_LAT,
        DEFAULT_MAP_CENTER_LNG,
        company_identity_defaults,
    )

    email_config = deepcopy(DEFAULT_EMAIL)
    email_config['from_name'] = DEFAULT_EMAIL_FROM_NAME
    maps_config = deepcopy(DEFAULT_GOOGLE_MAPS)
    maps_config['default_center_lat'] = DEFAULT_MAP_CENTER_LAT
    maps_config['default_center_lng'] = DEFAULT_MAP_CENTER_LNG

    payload = {
        'nuit': None,
        'commercial_registry': None,
        'industry': 'Imobiliário',
        'founded_year': None,
        'description': None,
        'logo_url': None,
        'favicon_url': None,
        'accent_color': None,
        'address_line1': None,
        'address_line2': None,
        'postal_code': None,
        'phone': None,
        'mobile': None,
        'support_email': None,
        'website': None,
        'banking': [],
        'financial_defaults': deepcopy(DEFAULT_FINANCIAL),
        'document_numbering': deepcopy(DEFAULT_DOCUMENT_NUMBERING),
        'contract_templates': deepcopy(DEFAULT_CONTRACT_TEMPLATES),
        'email_config': email_config,
        'whatsapp_config': deepcopy(DEFAULT_WHATSAPP),
        'google_maps_config': maps_config,
        'approval_defaults': deepcopy(DEFAULT_APPROVAL),
        'backup_settings': deepcopy(DEFAULT_BACKUP),
        'security_settings': deepcopy(DEFAULT_SECURITY),
    }
    payload.update(company_identity_defaults())
    return payload
