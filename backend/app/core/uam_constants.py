"""Constantes de gestão de utilizadores e acessos."""

from datetime import timedelta

from app.core.permissions import ROLE_DEFINITIONS, RoleCode

MAX_FAILED_LOGIN_ATTEMPTS = 5
ACCOUNT_LOCKOUT_DURATION = timedelta(minutes=15)

SYSTEM_ROLE_CODES: frozenset[str] = frozenset(item['code'] for item in ROLE_DEFINITIONS)

# Protected emails come from the active client pack (FGLC by default).
try:
    from app.clients.fglc.branding import PROTECTED_USER_EMAILS as PROTECTED_USER_EMAILS
except Exception:  # noqa: BLE001 — keep boot resilient if client pack missing
    PROTECTED_USER_EMAILS = frozenset({'admin@fglc.com'})
