"""Protecção de testes E2E — impede mutações na base operacional principal."""
from __future__ import annotations

import os
import re
from urllib.parse import urlparse

# Bases consideradas operacionais / principais (nunca mutar em E2E).
PROTECTED_DATABASE_NAMES: frozenset[str] = frozenset({
    'fglc_erp',
    'fglc',
    'postgres',
})

# Prefixo obrigatório para bases efémeras criadas automaticamente.
E2E_EPHEMERAL_PREFIX = 'fglc_erp_e2e_'

# Sufixos aceites para bases de teste dedicadas (permanentes em CI/dev).
E2E_DEDICATED_SUFFIXES = ('_test', '_e2e')


class E2ESafetyError(RuntimeError):
    """Bloqueio de execução E2E em ambiente não seguro."""


def database_name_from_url(url: str) -> str:
    """Extrai o nome da base de um URL SQLAlchemy/asyncpg."""
    if not url:
        return ''
    normalized = re.sub(r'\+asyncpg', '', url, count=1)
    parsed = urlparse(normalized)
    path = (parsed.path or '').lstrip('/')
    return path.split('?')[0].split('/')[0]


def is_dedicated_e2e_database(db_name: str) -> bool:
    """True se o nome indica uma base exclusiva para testes E2E."""
    if not db_name:
        return False
    if db_name.startswith(E2E_EPHEMERAL_PREFIX):
        return True
    return any(db_name.endswith(suffix) for suffix in E2E_DEDICATED_SUFFIXES)


def is_protected_database(url: str) -> bool:
    """True se a URL aponta para uma base que não deve ser alterada por E2E."""
    if os.getenv('ALLOW_E2E_ON_MAIN', '').strip().lower() in {'1', 'true', 'yes'}:
        return False

    db_name = database_name_from_url(url)
    if not db_name:
        return True

    if is_dedicated_e2e_database(db_name):
        return False

    if db_name in PROTECTED_DATABASE_NAMES:
        return True

    # Qualquer outra base desconhecida é tratada como protegida (fail-safe).
    return True


def resolve_e2e_database_url() -> str:
    """URL efectiva para E2E: E2E_DATABASE_URL tem prioridade sobre DATABASE_URL."""
    return (
        os.getenv('E2E_DATABASE_URL', '').strip()
        or os.getenv('DATABASE_URL', '').strip()
    )


def require_e2e_safe_from_env() -> str:
    """Verifica o ambiente ANTES de importar módulos que abrem sessões ORM.

    Deve ser chamado no topo dos scripts E2E destrutivos.
    """
    app_env = os.getenv('APP_ENV', os.getenv('app_env', 'development')).strip().lower()
    if app_env == 'production':
        raise E2ESafetyError(
            'ABORTO: testes E2E destrutivos estão proibidos com APP_ENV=production.'
        )

    url = resolve_e2e_database_url()
    if not url:
        raise E2ESafetyError(
            'ABORTO: DATABASE_URL não definido.\n'
            'Execute via: PYTHONPATH=. python scripts/run_e2e_safe.py'
        )

    db_name = database_name_from_url(url)
    if is_protected_database(url):
        raise E2ESafetyError(
            f"ABORTO: testes E2E não podem alterar a base principal '{db_name}'.\n"
            'A base operacional do ERP está protegida.\n\n'
            'Execução segura (recomendada):\n'
            '  cd backend && PYTHONPATH=. python scripts/run_e2e_safe.py\n\n'
            'Ou defina uma base dedicada:\n'
            '  export E2E_DATABASE_URL=postgresql+asyncpg://fglc:fglc_secret@localhost:5432/fglc_erp_test\n'
            '  PYTHONPATH=. python scripts/run_e2e_safe.py --skip-provision\n\n'
            'Ver documentação: backend/docs/E2E_TESTING.md'
        )

    return url


def format_safety_summary(url: str) -> str:
    db_name = database_name_from_url(url)
    ephemeral = db_name.startswith(E2E_EPHEMERAL_PREFIX)
    kind = 'efémera (será eliminada)' if ephemeral else 'dedicada E2E'
    return f'{db_name} [{kind}]'
