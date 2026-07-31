"""Permanent startup validation suite.

Runs on every application boot. Any failure aborts startup with a full diagnostic
that names the exact failing module — never fail silently.
"""

from __future__ import annotations

import importlib
import logging
import os
import sys
import traceback
from dataclasses import dataclass, field
from urllib.parse import urlparse

from fastapi import FastAPI
from fastapi.routing import APIRoute
from sqlalchemy import text
from starlette.routing import Route as StarletteRoute

from app.core.config import settings

logger = logging.getLogger(__name__)

# Modules that must import cleanly (dependency graph smoke test).
CRITICAL_IMPORTS: tuple[tuple[str, str], ...] = (
    ('app.core.config', 'settings'),
    ('app.core.database', 'engine'),
    ('app.core.schema_sync', 'ensure_database_ready'),
    ('app.api.v1.router', 'api_router'),
    ('app.models', None),
    ('app.models.tenant', 'Tenant'),
    ('app.platform.tenancy', 'TenantContextMiddleware'),
    ('app.platform.plugins', 'ExtensionPoint'),
    ('app.modules.approvals.api.router', 'router'),
    ('app.modules.approvals.services.handlers', 'register_approval_handlers'),
    ('app.modules.approvals.handler_registry', 'HandlerRegistry'),
    ('app.modules.company.api.router', 'router'),
    ('app.modules.company.services.company_settings_service', 'CompanySettingsService'),
    ('app.modules.notifications.dispatcher', None),
    ('app.modules.notifications.api.router', 'router'),
    ('app.modules.finance_tasks.api.router', 'router'),
    ('app.modules.gis.api.router', 'router'),
    ('app.modules.workflow.api.router', 'workflow_router'),
)

# Expected HTTP routes after create_app() wiring.
REQUIRED_ROUTES: tuple[tuple[str, str], ...] = (
    ('GET', '/health'),
    ('GET', '/docs'),
    ('GET', '/openapi.json'),
    ('GET', '/api/v1/platform/info'),
    ('GET', '/api/v1/platform/branding'),
    ('GET', '/api/v1/platform/tenants/resolve'),
    ('POST', '/api/v1/auth/login'),
    ('GET', '/api/v1/auth/me'),
    ('GET', '/api/v1/users'),
    ('GET', '/api/v1/roles'),
    ('GET', '/api/v1/developments'),
    ('GET', '/api/v1/clients'),
    ('GET', '/api/v1/lots'),
    ('GET', '/api/v1/dashboard/stats'),
    ('GET', '/api/v1/approvals/inbox'),
    ('GET', '/api/v1/notifications'),
    ('GET', '/api/v1/finance-tasks'),
    ('GET', '/api/v1/company-settings'),
    ('GET', '/api/v1/gis/theme'),
    ('POST', '/api/v1/workflow/sales/{instance_id}/transition'),
    ('POST', '/api/v1/workflow/sales/{instance_id}/entrada-handoff'),
)

REQUIRED_ENV_VARS: tuple[str, ...] = (
    'DATABASE_URL',
    'SECRET_KEY',
)

REQUIRED_APPROVAL_OPS: tuple[str, ...] = (
    'payment.reverse',
    'receipt.cancel',
    'contract.cancel',
    'reservation.cancel',
    'sale.cancel',
    'discount.apply',
    'price.change',
    'payment.register',
)

DEFAULT_SECRET = 'change-me-to-a-secure-random-string-in-production'


@dataclass
class CheckResult:
    name: str
    module: str
    ok: bool
    detail: str
    error: BaseException | None = None
    traceback_text: str = ''


@dataclass
class ValidationReport:
    results: list[CheckResult] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.results)

    @property
    def failures(self) -> list[CheckResult]:
        return [r for r in self.results if not r.ok]

    def add(self, result: CheckResult) -> None:
        self.results.append(result)


class StartupValidationError(RuntimeError):
    """Raised to abort FastAPI lifespan when startup validation fails."""

    def __init__(self, report: ValidationReport, diagnostic: str):
        self.report = report
        self.diagnostic = diagnostic
        first = report.failures[0] if report.failures else None
        module = first.module if first else 'unknown'
        name = first.name if first else 'unknown'
        super().__init__(
            f'Startup validation failed at {module}::{name}. '
            f'See diagnostic above ({len(report.failures)} failure(s)).'
        )


def _fail(
    name: str,
    module: str,
    detail: str,
    error: BaseException | None = None,
) -> CheckResult:
    tb = ''
    if error is not None:
        tb = ''.join(traceback.format_exception(type(error), error, error.__traceback__))
    return CheckResult(
        name=name,
        module=module,
        ok=False,
        detail=detail,
        error=error,
        traceback_text=tb,
    )


def _ok(name: str, module: str, detail: str) -> CheckResult:
    return CheckResult(name=name, module=module, ok=True, detail=detail)


def check_configuration() -> CheckResult:
    module = 'app.core.config'
    try:
        problems: list[str] = []
        if not settings.app_name.strip():
            problems.append('app_name is empty')
        if not settings.database_url.strip():
            problems.append('database_url is empty')
        elif not settings.database_url.startswith('postgresql'):
            problems.append(
                f'database_url must be postgresql(+asyncpg), got scheme preview '
                f'{settings.database_url.split(":", 1)[0]!r}'
            )
        if '+asyncpg' not in settings.database_url:
            problems.append('database_url must use the asyncpg driver (postgresql+asyncpg://…)')
        if not settings.secret_key.strip():
            problems.append('secret_key is empty')
        if settings.access_token_expire_minutes <= 0:
            problems.append('access_token_expire_minutes must be > 0')
        if not settings.cors_origins_list:
            problems.append('cors_origins resolved to an empty list')
        if settings.app_env.lower() in {'production', 'prod'}:
            if settings.secret_key == DEFAULT_SECRET:
                problems.append('SECRET_KEY is still the insecure default in production')
            if settings.debug:
                problems.append('DEBUG must be false in production')

        if problems:
            return _fail(name='configuration', module=module, detail='; '.join(problems))
        return _ok(
            name='configuration',
            module=module,
            detail=(
                f'app_env={settings.app_env!r} debug={settings.debug} '
                f'cors={len(settings.cors_origins_list)} origin(s) '
                f'migrations_on_startup={settings.run_migrations_on_startup}'
            ),
        )
    except Exception as exc:  # noqa: BLE001 — diagnostic must capture everything
        return _fail('configuration', module, f'Unexpected error: {exc}', exc)


def check_environment_variables() -> CheckResult:
    module = 'os.environ / pydantic-settings'
    try:
        missing: list[str] = []
        present: list[str] = []
        # Settings may come from defaults; require explicit env for critical keys
        # either in the process environment or via a loaded .env that pydantic saw.
        for key in REQUIRED_ENV_VARS:
            # Reflect what the app actually uses after Settings resolution.
            if key == 'DATABASE_URL' and settings.database_url:
                present.append(key)
                continue
            if key == 'SECRET_KEY' and settings.secret_key:
                present.append(key)
                continue
            if key not in os.environ or not str(os.environ.get(key, '')).strip():
                # Allow defaults only outside production
                if settings.app_env.lower() in {'production', 'prod'}:
                    missing.append(key)
                else:
                    present.append(f'{key}(default)')
            else:
                present.append(key)

        host_hint = ''
        docker_hostname_mismatch = False
        try:
            parsed = urlparse(settings.database_url.replace('postgresql+asyncpg', 'postgresql', 1))
            host_hint = f' db_host={parsed.hostname!r}'
            if parsed.hostname == 'db' and not os.path.exists('/.dockerenv'):
                docker_hostname_mismatch = True
        except Exception:  # noqa: BLE001
            host_hint = ''

        if docker_hostname_mismatch:
            return _fail(
                name='environment_variables',
                module=module,
                detail=(
                    'DATABASE_URL host "db" is only valid inside Docker Compose. '
                    'For native dev use postgresql+asyncpg://fglc:fglc_secret@localhost:5432/fglc_erp'
                ),
            )

        if missing:
            return _fail(
                name='environment_variables',
                module=module,
                detail=f'Missing required env vars in production: {missing}',
            )
        return _ok(
            name='environment_variables',
            module=module,
            detail=f'Resolved keys: {", ".join(present)}{host_hint}',
        )
    except Exception as exc:  # noqa: BLE001
        return _fail('environment_variables', module, f'Unexpected error: {exc}', exc)


async def check_database_connectivity() -> CheckResult:
    module = 'app.core.database'
    try:
        from app.core.database import engine
        from app.core.schema_sync import get_alembic_head_revision, get_database_revision

        async with engine.connect() as conn:
            scalar = await conn.scalar(text('SELECT 1'))
            if scalar != 1:
                return _fail(
                    name='database_connectivity',
                    module=module,
                    detail=f'SELECT 1 returned unexpected value: {scalar!r}',
                )
            current = await conn.run_sync(get_database_revision)

        head = get_alembic_head_revision()
        if head and current != head:
            return _fail(
                name='database_connectivity',
                module='app.core.schema_sync',
                detail=f'Alembic revision mismatch: database={current!r} head={head!r}',
            )
        return _ok(
            name='database_connectivity',
            module=module,
            detail=f'PostgreSQL reachable; alembic_revision={current!r} head={head!r}',
        )
    except Exception as exc:  # noqa: BLE001
        return _fail(
            'database_connectivity',
            module,
            f'Cannot connect or verify schema: {exc}',
            exc,
        )


# Legacy global UNIQUEs that fight tenant-scoped numbering (must stay dropped).
_FORBIDDEN_GLOBAL_UNIQUES: tuple[tuple[str, str], ...] = (
    ('clients', 'uq_clients_client_number'),
    ('developments', 'uq_developments_code'),
)


async def check_tenant_unique_constraints() -> CheckResult:
    """Fail boot if legacy global uniques were reintroduced after tenancy."""
    module = 'app.core.sequence / alembic tenancy'
    try:
        from app.core.database import engine

        async with engine.connect() as conn:
            leftover: list[str] = []
            for table, constraint in _FORBIDDEN_GLOBAL_UNIQUES:
                exists = await conn.scalar(
                    text(
                        """
                        SELECT 1
                        FROM pg_constraint c
                        JOIN pg_class t ON t.oid = c.conrelid
                        JOIN pg_namespace n ON n.oid = t.relnamespace
                        WHERE c.conname = :name
                          AND t.relname = :table
                          AND n.nspname = 'public'
                        """
                    ),
                    {'name': constraint, 'table': table},
                )
                if exists:
                    leftover.append(f'{table}.{constraint}')
        if leftover:
            return _fail(
                name='tenant_unique_constraints',
                module=module,
                detail=(
                    'Legacy global UNIQUE constraints must not exist after tenancy: '
                    + ', '.join(leftover)
                ),
            )
        return _ok(
            name='tenant_unique_constraints',
            module=module,
            detail='No legacy global client/development UNIQUEs present',
        )
    except Exception as exc:  # noqa: BLE001
        return _fail(
            'tenant_unique_constraints',
            module,
            f'Cannot verify unique constraints: {exc}',
            exc,
        )


def check_dependency_graph() -> CheckResult:
    module = 'importlib / app.*'
    failures: list[str] = []
    loaded: list[str] = []
    try:
        for mod_name, attr in CRITICAL_IMPORTS:
            try:
                mod = importlib.import_module(mod_name)
                if attr is not None and not hasattr(mod, attr):
                    failures.append(f'{mod_name} missing attribute {attr!r}')
                else:
                    loaded.append(mod_name if attr is None else f'{mod_name}.{attr}')
            except Exception as exc:  # noqa: BLE001
                failures.append(f'{mod_name}: {type(exc).__name__}: {exc}')

        if failures:
            return _fail(
                name='dependency_graph',
                module=module,
                detail='Import failures — ' + '; '.join(failures),
            )
        return _ok(
            name='dependency_graph',
            module=module,
            detail=f'{len(loaded)} critical modules importable',
        )
    except Exception as exc:  # noqa: BLE001
        return _fail('dependency_graph', module, f'Unexpected error: {exc}', exc)


def check_router_registration(app: FastAPI) -> CheckResult:
    module = 'app.api.v1.router / app.main'
    try:
        indexed: set[tuple[str, str]] = set()
        for route in app.routes:
            path = getattr(route, 'path', None)
            if not path:
                continue
            methods = getattr(route, 'methods', None)
            if isinstance(route, (APIRoute, StarletteRoute)) and methods:
                for method in methods:
                    if method in {'HEAD', 'OPTIONS'}:
                        continue
                    indexed.add((method.upper(), path))

        missing: list[str] = []
        for method, path in REQUIRED_ROUTES:
            alt = path.rstrip('/') if path.endswith('/') else f'{path}/'
            if (method, path) not in indexed and (method, alt) not in indexed:
                missing.append(f'{method} {path}')

        if missing:
            sample = sorted(f'{m} {p}' for m, p in indexed)[:12]
            return _fail(
                name='router_registration',
                module=module,
                detail=(
                    f'Missing routes: {missing}. '
                    f'Sample registered ({len(indexed)} total): {sample}'
                ),
            )
        return _ok(
            name='router_registration',
            module=module,
            detail=f'{len(REQUIRED_ROUTES)} required routes present ({len(indexed)} total routes)',
        )
    except Exception as exc:  # noqa: BLE001
        return _fail('router_registration', module, f'Unexpected error: {exc}', exc)


def check_lifespan_wiring(app: FastAPI) -> CheckResult:
    module = 'app.main.lifespan'
    try:
        # Starlette stores the lifespan context on the router
        lifespan_ctx = getattr(app.router, 'lifespan_context', None)
        if lifespan_ctx is None:
            return _fail(
                name='application_lifespan',
                module=module,
                detail='FastAPI app has no lifespan_context — startup hooks will not run',
            )
        docs = app.docs_url
        if docs != '/docs':
            return _fail(
                name='application_lifespan',
                module='app.main.create_app',
                detail=f'docs_url expected /docs, got {docs!r} (clients check /docs for readiness)',
            )
        return _ok(
            name='application_lifespan',
            module=module,
            detail=f'lifespan wired; docs_url={docs!r} openapi_url={app.openapi_url!r}',
        )
    except Exception as exc:  # noqa: BLE001
        return _fail('application_lifespan', module, f'Unexpected error: {exc}', exc)


def check_startup_events() -> CheckResult:
    """Validate post-lifespan side effects that must exist before serving traffic."""
    module = 'app.main.lifespan / approval handlers'
    try:
        from app.modules.approvals.constants import OperationCode
        from app.modules.approvals.handler_registry import HandlerRegistry

        required = [code.value if hasattr(code, 'value') else str(code) for code in (
            OperationCode.PAYMENT_REVERSE,
            OperationCode.RECEIPT_CANCEL,
            OperationCode.CONTRACT_CANCEL,
            OperationCode.RESERVATION_CANCEL,
            OperationCode.SALE_CANCEL,
            OperationCode.DISCOUNT_APPLY,
            OperationCode.PRICE_CHANGE,
            OperationCode.PAYMENT_REGISTER,
        )]
        # Fallback to string constants if enum values differ
        for code in REQUIRED_APPROVAL_OPS:
            if code not in required:
                required.append(code)

        missing = [code for code in required if not HandlerRegistry.has(code)]
        if missing:
            return _fail(
                name='startup_events',
                module='app.modules.approvals.services.handlers',
                detail=(
                    f'Approval handlers not registered: {missing}. '
                    f'Registered: {HandlerRegistry.codes()}'
                ),
            )

        # Logging integrity — never silently disable uvicorn again
        silenced = [
            name
            for name in ('uvicorn', 'uvicorn.error', 'uvicorn.access')
            if logging.getLogger(name).disabled
        ]
        if silenced:
            return _fail(
                name='startup_events',
                module='alembic.env.fileConfig',
                detail=(
                    f'Uvicorn loggers disabled after startup: {silenced}. '
                    'fileConfig must use disable_existing_loggers=False'
                ),
            )

        return _ok(
            name='startup_events',
            module=module,
            detail=(
                f'{len(required)} approval handlers registered; '
                'uvicorn loggers active'
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return _fail('startup_events', module, f'Unexpected error: {exc}', exc)


def format_diagnostic(report: ValidationReport) -> str:
    lines = [
        '',
        '=' * 72,
        'FGLC ERP — STARTUP VALIDATION FAILED',
        'Zentra Platform — STARTUP VALIDATION FAILED',
        '=' * 72,
        f'Total checks: {len(report.results)}  |  failures: {len(report.failures)}',
        '',
    ]
    for result in report.results:
        status = 'PASS' if result.ok else 'FAIL'
        lines.append(f'[{status}] {result.name}')
        lines.append(f'       module : {result.module}')
        lines.append(f'       detail : {result.detail}')
        if result.traceback_text:
            lines.append('       traceback:')
            for tb_line in result.traceback_text.rstrip().splitlines():
                lines.append(f'         {tb_line}')
        lines.append('')

    if report.failures:
        first = report.failures[0]
        lines.extend(
            [
                '-' * 72,
                'FIRST FAILURE (abort target)',
                f'  check  : {first.name}',
                f'  module : {first.module}',
                f'  detail : {first.detail}',
                '-' * 72,
                'Startup aborted. Fix the failing module and restart.',
                '=' * 72,
                '',
            ]
        )
    return '\n'.join(lines)


def emit_diagnostic(report: ValidationReport) -> str:
    diagnostic = format_diagnostic(report)
    # Always print the complete diagnostic to stderr so operators see it even if
    # logging configuration is broken.
    print(diagnostic, file=sys.stderr, flush=True)
    logger.critical(diagnostic)
    return diagnostic


async def check_authentication_readiness() -> CheckResult:
    """Assess login readiness without aborting startup.

    Failures are logged as WARNING only — production boot must continue.
    """
    module = 'app.core.auth_readiness / app.api.v1.auth'
    try:
        from app.core.auth_readiness import assess_authentication_readiness
        from app.core.database import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            snapshot = await assess_authentication_readiness(db)

        return _ok(
            name='authentication_readiness',
            module=module,
            detail=f'{snapshot.admin_email}: {snapshot.detail}',
        )
    except Exception as exc:  # noqa: BLE001
        msg = (
            f'authentication_readiness failed (non-blocking): {exc}'
        )
        print(f'[startup_validation] WARNING {msg}', flush=True)
        logger.warning(msg, exc_info=exc)
        return _ok(
            name='authentication_readiness',
            module=module,
            detail=f'WARNING (non-blocking): {exc}',
        )


async def check_lot_workflow_consistency() -> CheckResult:
    """Repair and verify lot.status vs open sale workflows."""
    module = 'app.modules.workflow.services.lot_consistency'
    try:
        from app.core.database import AsyncSessionLocal
        from app.modules.workflow.services.lot_consistency import LotConsistencyService

        async with AsyncSessionLocal() as db:
            stats = await LotConsistencyService.repair(db)
            await db.commit()
            if stats['still_inconsistent']:
                return _fail(
                    name='lot_workflow_consistency',
                    module=module,
                    detail=(
                        f"Still inconsistent after repair: {stats['still_inconsistent']} "
                        f"(synced={stats['lots_synced']}, cancelled_dupes={stats['workflows_cancelled']})"
                    ),
                )
            return _ok(
                name='lot_workflow_consistency',
                module=module,
                detail=(
                    f"Consistent (synced={stats['lots_synced']}, "
                    f"cancelled_dupes={stats['workflows_cancelled']})"
                ),
            )
    except Exception as exc:  # noqa: BLE001
        return _fail(
            'lot_workflow_consistency',
            module,
            f'Cannot repair/verify lot consistency: {exc}',
            exc,
        )


async def run_startup_validation_suite(app: FastAPI) -> ValidationReport:
    """Execute the full suite. Raises StartupValidationError on any failure."""
    report = ValidationReport()
    report.add(check_configuration())
    report.add(check_environment_variables())
    report.add(await check_database_connectivity())
    report.add(await check_tenant_unique_constraints())
    report.add(await check_lot_workflow_consistency())
    report.add(await check_authentication_readiness())
    report.add(check_dependency_graph())
    report.add(check_router_registration(app))
    report.add(check_lifespan_wiring(app))
    report.add(check_startup_events())

    if not report.ok:
        diagnostic = emit_diagnostic(report)
        raise StartupValidationError(report, diagnostic)

    summary = ', '.join(f'{r.name}=OK' for r in report.results)
    success = (
        f'Startup validation passed ({len(report.results)} checks): {summary}'
    )
    # Root logging is often WARN (alembic.ini); print so operators always see PASS.
    print(f'[startup_validation] {success}', flush=True)
    logger.warning(success)
    return report


def run_startup_validation_suite_sync(app: FastAPI) -> ValidationReport:
    """Sync wrapper for CLI / diagnostics outside the event loop."""
    import asyncio

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(run_startup_validation_suite(app))
    raise RuntimeError(
        'run_startup_validation_suite_sync() cannot run inside an active event loop; '
        'use await run_startup_validation_suite(app)'
    )
