"""Platform API for FGLC commercial backfill dry-run (Phase 3.2).

Apply is permanently blocked. Never writes commercial tenant_id.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, require_permission
from app.core import tenant_flags
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.commercial_backfill.constants import APPLY_BLOCKED_DETAIL
from app.modules.commercial_backfill.services.backfill_service import CommercialBackfillService
from app.modules.commercial_backfill.services.orphan_service import OrphanResolutionService
from app.modules.commercial_backfill.apply.engine import BackfillApplyEngine
from app.modules.commercial_backfill.apply.constants import APPLY_STILL_BLOCKED_DETAIL
from app.modules.commercial_backfill.apply.controlled_apply import ControlledApplyController
from app.modules.commercial_backfill.apply.controlled_constants import LIVE_BLOCKED_DETAIL
from app.modules.commercial_backfill.apply.go_nogo_gate import GoNoGoGate
from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError
from fastapi.responses import PlainTextResponse

router = APIRouter(
    prefix="/platform/migrations/fglc-commercial-backfill",
    tags=["fglc-commercial-backfill"],
)


def _require_enabled() -> None:
    if not tenant_flags.commercial_backfill_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")


class DryRunRequest(BaseModel):
    idempotency_key: str | None = Field(default=None, max_length=128)
    table: str | None = Field(default=None, max_length=120)


@router.post("/dry-run")
async def commercial_backfill_dry_run(
    body: DryRunRequest | None = None,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    body = body or DryRunRequest()
    report = await CommercialBackfillService.dry_run(
        db,
        correlation_id=x_correlation_id,
        idempotency_key=body.idempotency_key,
        table_filter=body.table,
    )
    await db.rollback()
    return report


@router.get("/report")
async def commercial_backfill_report(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return CommercialBackfillService.latest_report()


@router.get("/report/{table_name}")
async def commercial_backfill_table_report(
    table_name: str,
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return CommercialBackfillService.table_report(table_name)


@router.post("/validate")
async def commercial_backfill_validate(
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    result = await CommercialBackfillService.validate(db, correlation_id=x_correlation_id)
    await db.rollback()
    return result


@router.get("/diff")
async def commercial_backfill_diff(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return CommercialBackfillService.diff()


@router.post("/apply")
async def commercial_backfill_apply_blocked(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    """Explicit apply endpoint — always blocked in Phase 3.2."""
    _require_enabled()
    # Even if flags claim allow_apply, Phase 3.2 hard-blocks
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=APPLY_BLOCKED_DETAIL,
    )


# ── Phase 3.2A — orphan classification (no resolution apply) ─────────────────


@router.get("/orphans")
async def list_orphans(
    table: str | None = None,
    category: str | None = None,
    state: str | None = None,
    refresh: bool = False,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    if refresh or OrphanResolutionService.list_from_cache().get("ok") is False:
        await OrphanResolutionService.classify_and_cache(db, correlation_id=x_correlation_id)
        await db.rollback()
    return OrphanResolutionService.list_from_cache(
        table=table, category=category, state=state
    )


@router.get("/orphans/export")
async def export_orphans(
    format: str = "json",
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    if OrphanResolutionService.list_from_cache().get("ok") is False:
        await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
    if format == "csv":
        return PlainTextResponse(
            OrphanResolutionService.export_manual_mapping_csv(),
            media_type="text/csv",
        )
    return OrphanResolutionService.export_manual_mapping_json()


@router.get("/orphans/diff")
async def orphans_diff(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return OrphanResolutionService.diff()


@router.post("/orphans/validate")
async def orphans_validate(
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    result = await OrphanResolutionService.validate(db, correlation_id=x_correlation_id)
    await db.rollback()
    return result


@router.get("/orphans/{table_name}/{record_id}")
async def orphan_detail(
    table_name: str,
    record_id: str,
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    if OrphanResolutionService.list_from_cache().get("ok") is False:
        await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
    return OrphanResolutionService.get_orphan(table_name, record_id)


@router.post("/orphans/resolve")
async def orphans_resolve_blocked(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    """Resolution apply does not exist in Phase 3.2A."""
    _require_enabled()
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=(
            "Orphan resolution APPLY is blocked in Phase 3.2A. "
            "Classification and export only."
        ),
    )


# ── Phase 3.3 — apply preparation (READINESS ONLY) ───────────────────────────


class PrepareApplyRequest(BaseModel):
    batch_size: int | None = Field(default=None, ge=1, le=5000)


class SimulateApplyRequest(BaseModel):
    max_checkpoints: int = Field(default=3, ge=0, le=100)


@router.post("/prepare-apply")
async def prepare_apply(
    body: PrepareApplyRequest | None = None,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    body = body or PrepareApplyRequest()
    report = await BackfillApplyEngine.prepare_apply(
        db, correlation_id=x_correlation_id, batch_size=body.batch_size
    )
    await db.rollback()
    return report


@router.post("/validate-apply")
async def validate_apply(
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    report = await BackfillApplyEngine.validate_apply(db, correlation_id=x_correlation_id)
    await db.rollback()
    return report


@router.post("/simulate-apply")
async def simulate_apply(
    body: SimulateApplyRequest | None = None,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    body = body or SimulateApplyRequest()
    report = await BackfillApplyEngine.simulate_apply(
        db, correlation_id=x_correlation_id, max_checkpoints=body.max_checkpoints
    )
    await db.rollback()
    return report


@router.get("/estimate-runtime")
async def estimate_runtime(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return BackfillApplyEngine.estimate_runtime()


@router.get("/estimate-batches")
async def estimate_batches(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return BackfillApplyEngine.estimate_batches()


@router.get("/checkpoints")
async def show_checkpoints(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return BackfillApplyEngine.show_checkpoints()


@router.get("/resume-status")
async def resume_status(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return BackfillApplyEngine.resume_status()


@router.get("/rollback-status")
async def rollback_status(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return BackfillApplyEngine.rollback_status()


@router.get("/components")
async def component_status(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return BackfillApplyEngine.component_status()


@router.post("/execute-apply")
async def execute_apply_blocked(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    """Live apply remains blocked until Phase 3.5."""
    _require_enabled()
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=LIVE_BLOCKED_DETAIL)


# ── Phase 3.4 — controlled apply flow (live writes blocked) ──────────────────


class ConfirmRequest(BaseModel):
    phrase: str = Field(..., min_length=1, max_length=200)
    phrase_2: str = Field(..., min_length=1, max_length=200)
    operator: str | None = Field(default=None, max_length=120)


class StartRequest(BaseModel):
    max_batches: int | None = Field(default=5, ge=0, le=10000)
    force_live: bool = False


@router.post("/controlled/prepare")
async def controlled_prepare(
    body: PrepareApplyRequest | None = None,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    body = body or PrepareApplyRequest()
    report = await ControlledApplyController.prepare(
        db, correlation_id=x_correlation_id, batch_size=body.batch_size
    )
    await db.rollback()
    return report


@router.post("/controlled/confirm")
async def controlled_confirm(
    body: ConfirmRequest | None = None,
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    body = body or ConfirmRequest()
    try:
        return ControlledApplyController.confirm(
            phrase=body.phrase, phrase_2=body.phrase_2, operator=body.operator
        )
    except ApplyNotAllowedError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/controlled/start")
async def controlled_start(
    body: StartRequest | None = None,
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    body = body or StartRequest()
    try:
        report = await ControlledApplyController.start(
            db, max_batches=body.max_batches, force_live=body.force_live
        )
        await db.rollback()
        return report
    except ApplyNotAllowedError as exc:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/controlled/pause")
async def controlled_pause(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    try:
        return ControlledApplyController.pause()
    except ApplyNotAllowedError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/controlled/resume")
async def controlled_resume(
    body: StartRequest | None = None,
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    body = body or StartRequest()
    try:
        report = await ControlledApplyController.resume(db, max_batches=body.max_batches)
        await db.rollback()
        return report
    except ApplyNotAllowedError as exc:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/controlled/rollback")
async def controlled_rollback(
    reason: str | None = None,
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    report = await ControlledApplyController.rollback(db, reason=reason)
    await db.rollback()
    return report


@router.get("/controlled/status")
async def controlled_status(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return ControlledApplyController.status()


@router.post("/controlled/verify")
async def controlled_verify(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    report = await ControlledApplyController.verify(db)
    await db.rollback()
    return report


# ── Phase 3.5 — GO/NO-GO preflight (no writes) ───────────────────────────────


@router.post("/go-nogo")
async def go_nogo_evaluate(
    body: PrepareApplyRequest | None = None,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    """Final GO/NO-GO preflight. Never writes tenant_id."""
    _require_enabled()
    body = body or PrepareApplyRequest()
    report = await GoNoGoGate.evaluate(
        db, correlation_id=x_correlation_id, batch_size=body.batch_size
    )
    await db.rollback()
    return report


@router.get("/go-nogo")
async def go_nogo_report(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return GoNoGoGate.latest()


@router.get("/go-nogo/allow-apply")
async def go_nogo_allow_apply(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    return GoNoGoGate.allow_apply()


@router.get("/operational-gate")
async def operational_gate_status(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_enabled()
    from app.modules.commercial_backfill.apply.operational_gate import OperationalExecutionGate

    return OperationalExecutionGate.status()
