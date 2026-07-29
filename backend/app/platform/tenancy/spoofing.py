"""Tenant spoofing detection — log-only or block depending on feature flags."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from uuid import UUID

from app.core import tenant_flags
from app.platform.tenancy.exceptions import TenantSpoofingError
from app.platform.tenancy import metrics

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class SpoofingInput:
    resolved_tenant_id: UUID | None = None
    resolved_slug: str | None = None
    jwt_tenant_id: UUID | None = None
    jwt_tenant_slug: str | None = None
    header_tenant_id: UUID | None = None
    header_tenant_slug: str | None = None
    domain_tenant_slug: str | None = None
    payload_tenant_id: UUID | None = None
    route: str = ''
    correlation_id: str = ''


@dataclass(slots=True)
class SpoofingResult:
    conflict_codes: list[str] = field(default_factory=list)
    blocked: bool = False
    block_message: str | None = None
    status_code: int = 403

    @property
    def has_conflicts(self) -> bool:
        return bool(self.conflict_codes)


def _conflict(code: str, message: str, result: SpoofingResult, *, route: str = '', correlation_id: str = '') -> None:
    result.conflict_codes.append(code)
    metrics.increment(metrics.RESOLUTION_CONFLICT)
    logger.warning(
        'tenant_spoofing_conflict',
        extra={
            'conflict_code': code,
            'detail': message,
            'route': route,
            'correlation_id': correlation_id,
        },
    )


def evaluate_spoofing(inp: SpoofingInput) -> SpoofingResult:
    """Detect cross-source tenant inconsistencies."""
    result = SpoofingResult()
    block = tenant_flags.should_block_on_conflict()

    route = inp.route
    corr = inp.correlation_id

    if inp.jwt_tenant_id and inp.resolved_tenant_id and inp.jwt_tenant_id != inp.resolved_tenant_id:
        code = 'jwt_tenant_id_mismatch'
        _conflict(code, 'JWT tenant_id differs from resolved tenant', result, route=route, correlation_id=corr)
        if block or tenant_flags.require_tenant_claim_match():
            result.blocked = True
            result.block_message = 'Tenant context conflict'
            result.status_code = 401

    if (
        inp.jwt_tenant_slug
        and inp.resolved_slug
        and inp.jwt_tenant_slug.lower() != inp.resolved_slug.lower()
    ):
        code = 'jwt_tenant_slug_mismatch'
        _conflict(code, 'JWT tenant_slug differs from resolved tenant', result, route=route, correlation_id=corr)
        if block:
            result.blocked = True
            result.block_message = result.block_message or 'Tenant context conflict'
            result.status_code = 401

    if inp.header_tenant_id and inp.resolved_tenant_id and inp.header_tenant_id != inp.resolved_tenant_id:
        code = 'header_tenant_id_mismatch'
        _conflict(code, 'Header tenant id differs from resolved tenant', result, route=route, correlation_id=corr)
        if block:
            result.blocked = True
            result.block_message = result.block_message or 'Tenant context conflict'

    if (
        inp.header_tenant_slug
        and inp.resolved_slug
        and inp.header_tenant_slug.lower() != inp.resolved_slug.lower()
    ):
        code = 'header_tenant_slug_mismatch'
        _conflict(code, 'Header tenant slug differs from resolved tenant', result, route=route, correlation_id=corr)
        if block:
            result.blocked = True
            result.block_message = result.block_message or 'Tenant context conflict'

    if (
        inp.domain_tenant_slug
        and inp.resolved_slug
        and inp.domain_tenant_slug.lower() != inp.resolved_slug.lower()
    ):
        code = 'domain_tenant_slug_mismatch'
        _conflict(code, 'Host-derived slug differs from resolved tenant', result, route=route, correlation_id=corr)
        if block:
            result.blocked = True
            result.block_message = result.block_message or 'Tenant context conflict'

    if inp.payload_tenant_id and inp.resolved_tenant_id and inp.payload_tenant_id != inp.resolved_tenant_id:
        code = 'payload_tenant_id_mismatch'
        _conflict(code, 'Payload tenant_id must not override request context', result, route=route, correlation_id=corr)
        if block or tenant_flags.enforcement_enabled():
            result.blocked = True
            result.block_message = result.block_message or 'Invalid tenant in request'

    if result.conflict_codes:
        logger.warning(
            'tenant_resolution_conflicts',
            extra={
                'conflict_codes': result.conflict_codes,
                'route': inp.route,
                'correlation_id': inp.correlation_id,
                'blocked': result.blocked,
            },
        )

    return result


def raise_if_blocked(result: SpoofingResult) -> None:
    if result.blocked and result.block_message:
        raise TenantSpoofingError(result.block_message, status_code=result.status_code)
