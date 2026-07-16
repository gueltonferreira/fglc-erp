"""FGLC branding and identity defaults (client layer).

Platform company settings consume these via ``default_company_payload()``.
"""

from __future__ import annotations

COMPANY_LEGAL_NAME = 'FGLC Grupo'
COMPANY_TRADE_NAME = 'FGLC ERP'
COMPANY_EMAIL = 'admin@fglc.com'
DEFAULT_EMAIL_FROM_NAME = 'FGLC ERP'
PROTECTED_USER_EMAILS: frozenset[str] = frozenset({COMPANY_EMAIL})

# Maputo defaults used by company maps seed
DEFAULT_CITY = 'Maputo'
DEFAULT_PROVINCE = 'Maputo'
DEFAULT_COUNTRY_CODE = 'MZ'
DEFAULT_MAP_CENTER_LAT = -25.9692
DEFAULT_MAP_CENTER_LNG = 32.5732
PRIMARY_COLOR = '#1B4D3E'
SECONDARY_COLOR = '#C4A35A'


def company_identity_defaults() -> dict:
    """Identity fields only — financial defaults stay in company module."""
    return {
        'legal_name': COMPANY_LEGAL_NAME,
        'trade_name': COMPANY_TRADE_NAME,
        'email': COMPANY_EMAIL,
        'city': DEFAULT_CITY,
        'province': DEFAULT_PROVINCE,
        'country': DEFAULT_COUNTRY_CODE,
        'primary_color': PRIMARY_COLOR,
        'secondary_color': SECONDARY_COLOR,
    }
