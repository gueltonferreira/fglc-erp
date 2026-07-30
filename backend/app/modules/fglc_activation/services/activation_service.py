"""FGLC activation orchestration — dry_run / apply / validate / rollback (Phase 3.1)."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select, text, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.fglc.branding import company_identity_defaults
from app.core import tenant_flags
from app.models.global_user import GlobalUser
from app.models.legacy_identity_link import LegacyIdentityLink
from app.models.rbac import Role
from app.models.subscription_plans import Subscription, SubscriptionPlan, PlanFeature, PlanLimit
from app.models.tenant import FGLC_TENANT_ID, FGLC_TENANT_SLUG, Tenant
from app.models.tenant_branding import TenantBranding
from app.models.tenant_domain import TenantDomain
from app.models.tenant_management_enums import (
    DomainVerificationStatus,
    MembershipStatus,
    MigrationStatus,
    SSLStatus,
    SubscriptionStatus,
    TenantStatus,
    UserStatus,
)
from app.models.tenant_membership import TenantMembership
from app.models.tenant_migration_status import TenantMigrationStatus
from app.models.tenant_rbac import TenantRole
from app.models.tenant_settings import TenantSettings
from app.models.user import User
from app.modules.company.constants import DEFAULT_DOCUMENT_NUMBERING, DEFAULT_FINANCIAL
from app.modules.fglc_activation import constants as C
from app.modules.fglc_activation.branding_resolver import resolve_branding, ZENTRA_BRANDING
from app.modules.identity.services.dual_identity_service import DualIdentityService, LEGACY_SOURCE_FGLC
from app.modules.identity.services.membership_service import MembershipService
from app.platform.tenancy.service import ensure_default_tenant

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _action(existing: bool) -> str:
    return "reconcile" if existing else "create"


def _checksum(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class FglcActivationService:
    """Idempotent FGLC platform activation. Commercial tables are never touched."""

    @classmethod
    async def dry_run(
        cls,
        db: AsyncSession,
        *,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict:
        report = await cls._build_plan(db, persist=False, correlation_id=correlation_id, idempotency_key=idempotency_key)
        report["mode"] = "dry_run"
        report["persisted"] = False
        return report

    @classmethod
    async def apply(
        cls,
        db: AsyncSession,
        *,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        force_identity: bool = False,
        force_membership: bool = False,
        force_subscription: bool = False,
    ) -> dict:
        if not tenant_flags.fglc_activation_apply_allowed():
            return {
                "ok": False,
                "blocked": True,
                "mode": "apply",
                "reason": "apply_not_allowed",
                "detail": "Apply blocked: production or mode!=apply or activation disabled",
                "persisted": False,
            }
        report = await cls._build_plan(
            db,
            persist=True,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
            force_identity=force_identity or tenant_flags.fglc_identity_linking_enabled(),
            force_membership=force_membership or tenant_flags.fglc_membership_bootstrap_enabled(),
            force_subscription=force_subscription or tenant_flags.fglc_subscription_bootstrap_enabled(),
        )
        if report.get("blocked"):
            await db.rollback()
            report["mode"] = "apply"
            report["persisted"] = False
            return report
        await db.flush()
        report["mode"] = "apply"
        report["persisted"] = True
        return report

    @classmethod
    async def validate(cls, db: AsyncSession) -> dict:
        plan = await cls._build_plan(db, persist=False)
        checks = {
            "tenant_fglc_unique": plan["tenant"]["slug"] == FGLC_TENANT_SLUG,
            "tenant_uuid_canonical": plan["tenant"]["id"] == str(FGLC_TENANT_ID),
            "enforcement_off": tenant_flags.enforcement_mode() == "off",
            "global_identity_login_disabled": not tenant_flags.global_identity_login_enabled(),
            "require_active_membership_disabled": not tenant_flags.require_active_membership(),
            "tenant_switching_disabled": not tenant_flags.allow_tenant_switching(),
            "no_commercial_backfill": plan["commercial_tables_touched"] is False,
            "conflicts": len(plan.get("conflicts", [])) == 0,
            "owner_or_admin_planned": plan.get("owner_guaranteed", False),
        }
        return {
            "ok": all(checks.values()),
            "checks": checks,
            "checksum": plan.get("checksum"),
            "flags": cls._flag_snapshot(),
        }

    @classmethod
    async def rollback_bootstrap(cls, db: AsyncSession) -> dict:
        """Delete only rows created by this phase (journal in tenant.metadata). Never touches commercial data."""
        tenant = await db.get(Tenant, FGLC_TENANT_ID)
        if tenant is None:
            return {"ok": False, "reason": "tenant_missing"}
        meta = dict(tenant.tenant_metadata or {})
        journal = meta.get(C.BOOTSTRAP_META_KEY) or {}
        if not journal.get("created_by_phase_3_1"):
            return {"ok": False, "reason": "no_bootstrap_journal", "detail": "Nothing to roll back safely"}

        deleted: dict[str, int] = {}

        async def _soft_delete(model, ids: list[str], label: str) -> None:
            count = 0
            for raw in ids or []:
                row = await db.get(model, UUID(raw))
                if row is None:
                    continue
                # Only delete if still belongs to FGLC and marked bootstrap if applicable
                if hasattr(row, "tenant_id") and getattr(row, "tenant_id") != FGLC_TENANT_ID:
                    continue
                if hasattr(row, "deleted_at"):
                    row.deleted_at = _now()
                else:
                    await db.delete(row)
                count += 1
            deleted[label] = count

        await _soft_delete(TenantDomain, journal.get("domain_ids"), "domains")
        await _soft_delete(TenantBranding, journal.get("branding_ids"), "branding")
        await _soft_delete(TenantSettings, journal.get("settings_ids"), "settings")
        await _soft_delete(Subscription, journal.get("subscription_ids"), "subscriptions")
        await _soft_delete(TenantRole, journal.get("role_ids"), "roles")
        await _soft_delete(TenantMembership, journal.get("membership_ids"), "memberships")
        await _soft_delete(LegacyIdentityLink, journal.get("link_ids"), "links")

        # GlobalUsers created by bootstrap only (never delete pre-existing)
        gu_deleted = 0
        for raw in journal.get("global_user_ids") or []:
            gu = await db.get(GlobalUser, UUID(raw))
            if gu is None:
                continue
            gu.deleted_at = _now()
            gu_deleted += 1
        deleted["global_users"] = gu_deleted

        # Clear journal only
        meta.pop(C.BOOTSTRAP_META_KEY, None)
        tenant.tenant_metadata = meta
        await db.flush()
        return {
            "ok": True,
            "deleted": deleted,
            "commercial_tables_touched": False,
            "passwords_altered": False,
            "preexisting_preserved": True,
        }

    @classmethod
    async def latest_report(cls, db: AsyncSession) -> dict:
        return await cls.dry_run(db)

    @classmethod
    def _flag_snapshot(cls) -> dict:
        return {
            "fglc_tenant_activation_enabled": tenant_flags.fglc_tenant_activation_enabled(),
            "fglc_tenant_activation_mode": tenant_flags.fglc_tenant_activation_mode(),
            "fglc_identity_linking_enabled": tenant_flags.fglc_identity_linking_enabled(),
            "fglc_membership_bootstrap_enabled": tenant_flags.fglc_membership_bootstrap_enabled(),
            "fglc_subscription_bootstrap_enabled": tenant_flags.fglc_subscription_bootstrap_enabled(),
            "tenant_enforcement": tenant_flags.enforcement_mode(),
            "global_identity_login_enabled": tenant_flags.global_identity_login_enabled(),
            "require_active_membership": tenant_flags.require_active_membership(),
            "allow_tenant_switching": tenant_flags.allow_tenant_switching(),
        }

    @classmethod
    async def _build_plan(
        cls,
        db: AsyncSession,
        *,
        persist: bool,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        force_identity: bool = False,
        force_membership: bool = False,
        force_subscription: bool = False,
    ) -> dict:
        correlation_id = correlation_id or str(uuid.uuid4())
        idempotency_key = idempotency_key or str(uuid.uuid4())
        conflicts: list[dict] = []
        journal: dict[str, list[str]] = {
            "domain_ids": [],
            "branding_ids": [],
            "settings_ids": [],
            "subscription_ids": [],
            "role_ids": [],
            "global_user_ids": [],
            "link_ids": [],
            "membership_ids": [],
            "created_by_phase_3_1": True,
            "correlation_id": correlation_id,
            "idempotency_key": idempotency_key,
        }

        # ── Tenant ──────────────────────────────────────────────────────────
        tenant = await ensure_default_tenant(db)
        identity = company_identity_defaults()
        tenant_action = "reconcile"
        if tenant.id != FGLC_TENANT_ID or tenant.slug != FGLC_TENANT_SLUG:
            conflicts.append({"type": "tenant_identity_mismatch", "id": str(tenant.id), "slug": tenant.slug})
        if persist and not conflicts:
            tenant.legal_name = tenant.legal_name or identity.get("legal_name") or "FGLC Grupo"
            tenant.name = tenant.name or identity.get("trade_name") or "FGLC ERP"
            tenant.country_code = "MZ"
            tenant.timezone = "Africa/Maputo"
            tenant.locale = "pt-MZ"
            tenant.currency = "MZN"
            tenant.client_pack = "fglc"
            tenant.status = TenantStatus.ACTIVE
            tenant.is_active = True
            if tenant.activated_at is None:
                tenant.activated_at = _now()
            meta = dict(tenant.tenant_metadata or {})
            meta["migration"] = {
                "phase": "3.1",
                "name": C.MIGRATION_NAME,
                "correlation_id": correlation_id,
            }
            tenant.tenant_metadata = meta
        tenant_section = {
            "action": tenant_action,
            "id": str(tenant.id),
            "slug": tenant.slug,
            "legal_name": tenant.legal_name,
            "status": tenant.status,
            "country_code": "MZ" if persist else (tenant.country_code or "MZ"),
            "timezone": "Africa/Maputo" if persist else (tenant.timezone or "Africa/Maputo"),
            "locale": "pt-MZ" if persist else (tenant.locale or "pt-MZ"),
            "currency": "MZN" if persist else (tenant.currency or "MZN"),
        }

        # ── Domains ─────────────────────────────────────────────────────────
        domains_out = []
        for host, primary in [(C.PRIMARY_HOST, True), *[(h, False) for h in C.SECONDARY_HOSTS]]:
            existing = (
                await db.execute(
                    select(TenantDomain).where(
                        TenantDomain.host == host,
                        TenantDomain.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            if existing and existing.tenant_id != FGLC_TENANT_ID:
                conflicts.append({"type": "domain_owned_by_other_tenant", "host": host})
                continue
            action = _action(existing is not None)
            domains_out.append({"host": host, "is_primary": primary, "action": action})
            if persist and existing is None and not conflicts:
                row = TenantDomain(
                    tenant_id=FGLC_TENANT_ID,
                    host=host,
                    kind="custom" if host == C.PRIMARY_HOST else "subdomain",
                    is_primary=primary,
                    verification_status=DomainVerificationStatus.VERIFIED,
                    verified_at=_now(),
                    ssl_status=SSLStatus.ACTIVE if host == C.PRIMARY_HOST else SSLStatus.PENDING,
                )
                db.add(row)
                await db.flush()
                journal["domain_ids"].append(str(row.id))
            elif persist and existing is not None:
                existing.is_primary = primary
                existing.verification_status = DomainVerificationStatus.VERIFIED

        # ── Branding ────────────────────────────────────────────────────────
        branding_existing = (
            await db.execute(
                select(TenantBranding).where(
                    TenantBranding.tenant_id == FGLC_TENANT_ID,
                    TenantBranding.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        branding_payload = await resolve_branding(db, tenant_id=FGLC_TENANT_ID, slug=FGLC_TENANT_SLUG)
        branding_section = {
            "action": _action(branding_existing is not None),
            "product_name": branding_payload.get("product_name"),
            "primary_color": branding_payload.get("primary_color"),
            "source": branding_payload.get("source"),
            "zentra_separate": ZENTRA_BRANDING["product_name"] != branding_payload.get("product_name"),
        }
        if persist and branding_existing is None and not conflicts:
            row = TenantBranding(
                tenant_id=FGLC_TENANT_ID,
                product_name=identity.get("trade_name") or "FGLC ERP",
                logo_url=branding_payload.get("logo_url"),
                favicon_url=branding_payload.get("favicon_url"),
                primary_color=branding_payload.get("primary_color") or identity.get("primary_color"),
                secondary_color=branding_payload.get("secondary_color") or identity.get("secondary_color"),
                accent_color=branding_payload.get("accent_color"),
                support_email=branding_payload.get("support_email") or identity.get("email"),
                footer_text=identity.get("legal_name") or "FGLC Grupo",
                login_background_url=branding_payload.get("login_background_url"),
            )
            db.add(row)
            await db.flush()
            journal["branding_ids"].append(str(row.id))

        # ── Settings ────────────────────────────────────────────────────────
        settings_existing = (
            await db.execute(
                select(TenantSettings).where(
                    TenantSettings.tenant_id == FGLC_TENANT_ID,
                    TenantSettings.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        numbering = dict(DEFAULT_DOCUMENT_NUMBERING)
        settings_section = {
            "action": _action(settings_existing is not None),
            "timezone": "Africa/Maputo",
            "default_language": "pt-MZ",
            "currency": DEFAULT_FINANCIAL.get("currency_code", "MZN"),
            "document_prefixes_preserved": True,
            "sequences_reset": False,
        }
        if persist and settings_existing is None and not conflicts:
            row = TenantSettings(
                tenant_id=FGLC_TENANT_ID,
                timezone="Africa/Maputo",
                default_language="pt-MZ",
                numbering_configuration=numbering,
                document_prefixes={
                    k: v.get("prefix") for k, v in numbering.items() if isinstance(v, dict)
                },
                currency_formatting={
                    "code": "MZN",
                    "symbol": DEFAULT_FINANCIAL.get("currency_symbol", "Mt"),
                },
                datetime_formats={"date": "dd/MM/yyyy", "datetime": "dd/MM/yyyy HH:mm"},
                tax_configuration={"country": "MZ"},
                modules_enabled={
                    "crm": True,
                    "gis": True,
                    "sales": True,
                    "finance": True,
                    "approvals": True,
                },
                business_rules={"source": "fglc_legacy", "phase": "3.1"},
            )
            db.add(row)
            await db.flush()
            journal["settings_ids"].append(str(row.id))

        # ── Subscription / plan ─────────────────────────────────────────────
        plan = (
            await db.execute(
                select(SubscriptionPlan).where(
                    SubscriptionPlan.code == C.FGLC_LEGACY_PLAN_CODE,
                    SubscriptionPlan.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        sub = (
            await db.execute(
                select(Subscription).where(
                    Subscription.tenant_id == FGLC_TENANT_ID,
                    Subscription.deleted_at.is_(None),
                    Subscription.status.in_([SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIAL]),
                )
            )
        ).scalar_one_or_none()
        subscription_section = {
            "action": _action(sub is not None),
            "plan_code": C.FGLC_LEGACY_PLAN_CODE,
            "plan_exists": plan is not None,
            "billing_enabled": False,
            "charges_created": False,
            "limits_block_fglc": False,
            "bootstrap_flag": force_subscription,
        }
        if persist and force_subscription and not conflicts:
            if plan is None:
                plan = SubscriptionPlan(
                    code=C.FGLC_LEGACY_PLAN_CODE,
                    name=C.FGLC_LEGACY_PLAN_NAME,
                    description="Plano interno FGLC — sem cobrança; preserva módulos actuais.",
                    billing_interval="none",
                    price={"amount": "0.00", "currency": "MZN", "billing": False},
                    currency="MZN",
                    is_public=False,
                    status="active",
                    trial_days=0,
                )
                db.add(plan)
                await db.flush()
                for key in ("modules.crm", "modules.gis", "modules.approvals", "modules.api_access", "modules.sales", "modules.finance"):
                    db.add(PlanFeature(plan_id=plan.id, feature_key=key, enabled=True))
                from decimal import Decimal

                db.add(
                    PlanLimit(
                        plan_id=plan.id,
                        limit_key="users.max",
                        limit_value=Decimal("-1"),
                        unit="users",
                        hard_limit=False,
                    )
                )
                await db.flush()
            if sub is None:
                sub = Subscription(
                    tenant_id=FGLC_TENANT_ID,
                    plan_id=plan.id,
                    status=SubscriptionStatus.ACTIVE,
                    started_at=_now(),
                    current_period_start=_now(),
                    cancel_at_period_end=False,
                    external_reference=f"phase3.1:{correlation_id}",
                )
                db.add(sub)
                await db.flush()
                journal["subscription_ids"].append(str(sub.id))
                tenant.plan_id = plan.id
            subscription_section["action"] = "create" if journal["subscription_ids"] else "reconcile"
            subscription_section["plan_exists"] = True

        # ── Roles ───────────────────────────────────────────────────────────
        roles_out = []
        role_by_code: dict[str, TenantRole] = {}
        for code, name, desc in C.TENANT_STANDARD_ROLES:
            existing_role = (
                await db.execute(
                    select(TenantRole).where(
                        TenantRole.tenant_id == FGLC_TENANT_ID,
                        TenantRole.code == code,
                        TenantRole.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            roles_out.append({"code": code, "name": name, "action": _action(existing_role is not None)})
            if persist and existing_role is None and not conflicts:
                existing_role = TenantRole(
                    tenant_id=FGLC_TENANT_ID,
                    code=code,
                    name=name,
                    description=desc,
                    is_system=True,
                    is_active=True,
                )
                db.add(existing_role)
                await db.flush()
                journal["role_ids"].append(str(existing_role.id))
            if existing_role is not None:
                role_by_code[code] = existing_role

        # ── Identity inventory ──────────────────────────────────────────────
        users = (
            await db.execute(
                select(User).where(
                    User.tenant_id == FGLC_TENANT_ID,
                    User.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        users_by_email = {u.email.strip().lower(): u for u in users if u.email}

        identity_rows = []
        owner_guaranteed = False
        for email in sorted(C.OPERATIONAL_USER_EMAILS):
            legacy = users_by_email.get(email)
            if legacy is None:
                conflicts.append({"type": "legacy_user_missing", "email": email})
                continue
            role = await db.get(Role, legacy.role_id) if legacy.role_id else None
            legacy_code = getattr(role, "code", None)
            if legacy_code == "platform_admin":
                conflicts.append({"type": "platform_role_excluded", "email": email})
                continue
            tenant_role_code = (
                "tenant_owner"
                if email == C.OWNER_EMAIL
                else C.LEGACY_TO_TENANT_ROLE.get(legacy_code or "", "commercial")
            )
            if tenant_role_code == "tenant_owner":
                owner_guaranteed = True

            existing_gu = (
                await db.execute(
                    select(GlobalUser).where(
                        GlobalUser.email == email,
                        GlobalUser.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            existing_link = (
                await db.execute(
                    select(LegacyIdentityLink).where(
                        LegacyIdentityLink.legacy_source == LEGACY_SOURCE_FGLC,
                        LegacyIdentityLink.legacy_user_id == legacy.id,
                        LegacyIdentityLink.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            if existing_link and existing_gu and existing_link.global_user_id != existing_gu.id:
                conflicts.append({"type": "ambiguous_identity_link", "email": email})
                continue
            # Conflict: another legacy linked to same email's global user incorrectly
            if existing_gu:
                other_link = (
                    await db.execute(
                        select(LegacyIdentityLink).where(
                            LegacyIdentityLink.global_user_id == existing_gu.id,
                            LegacyIdentityLink.legacy_user_id != legacy.id,
                            LegacyIdentityLink.status == "active",
                            LegacyIdentityLink.deleted_at.is_(None),
                        )
                    )
                ).scalar_one_or_none()
                if other_link:
                    conflicts.append({"type": "global_user_multi_legacy", "email": email})
                    continue

            membership_existing = None
            if existing_gu:
                membership_existing = await MembershipService.get_membership(
                    db, tenant_id=FGLC_TENANT_ID, global_user_id=existing_gu.id
                )

            row_plan = {
                "email": email,
                "legacy_user_id": str(legacy.id),
                "legacy_active": bool(legacy.is_active),
                "legacy_role": legacy_code,
                "tenant_role": tenant_role_code,
                "must_change_password": bool(legacy.must_change_password),
                "locked": legacy.locked_until is not None,
                "global_user_action": _action(existing_gu is not None),
                "link_action": _action(existing_link is not None),
                "membership_action": _action(membership_existing is not None),
                "password_hash_copied": False,
                "password_altered": False,
            }

            if persist and force_identity and not conflicts and legacy.is_active:
                if existing_gu is None:
                    existing_gu = GlobalUser(
                        email=email,
                        hashed_password=legacy.hashed_password,  # copy — no rehash
                        full_name=legacy.full_name,
                        phone=legacy.phone,
                        status=UserStatus.ACTIVE if legacy.is_active else UserStatus.DISABLED,
                        must_change_password=legacy.must_change_password,
                        failed_login_attempts=legacy.failed_login_attempts or 0,
                        locked_until=legacy.locked_until,
                    )
                    db.add(existing_gu)
                    await db.flush()
                    journal["global_user_ids"].append(str(existing_gu.id))
                    row_plan["global_user_action"] = "create"
                    row_plan["password_hash_copied"] = True
                elif existing_gu.hashed_password != legacy.hashed_password:
                    # Do not alter password — report only
                    row_plan["password_hash_diverged"] = True

                if existing_link is None:
                    existing_link = await DualIdentityService.link_identity(
                        db,
                        legacy_user_id=legacy.id,
                        global_user_id=existing_gu.id,
                        tenant_id=FGLC_TENANT_ID,
                    )
                    journal["link_ids"].append(str(existing_link.id))
                    row_plan["link_action"] = "create"

            if (
                persist
                and force_membership
                and not conflicts
                and legacy.is_active
                and existing_gu is not None
            ):
                if membership_existing is None:
                    membership_existing = await MembershipService.create(
                        db,
                        tenant_id=FGLC_TENANT_ID,
                        global_user_id=existing_gu.id,
                        is_owner=(tenant_role_code == "tenant_owner"),
                        default_role_code=tenant_role_code,
                        status=MembershipStatus.ACTIVE,
                    )
                    journal["membership_ids"].append(str(membership_existing.id))
                    row_plan["membership_action"] = "create"
                    tr = role_by_code.get(tenant_role_code)
                    if tr is not None:
                        await MembershipService.assign_role(
                            db, membership_id=membership_existing.id, tenant_role_id=tr.id
                        )

            identity_rows.append(row_plan)

        if not owner_guaranteed and any(r["email"] == C.OWNER_EMAIL for r in identity_rows):
            owner_guaranteed = True
        if not any(r.get("tenant_role") in {"tenant_owner", "tenant_administrator"} for r in identity_rows):
            if persist and force_membership:
                conflicts.append({"type": "no_owner_or_admin"})

        # ── Commercial guard ────────────────────────────────────────────────
        commercial_touched = False
        commercial_counts = {}
        for table in C.COMMERCIAL_TABLES_FORBIDDEN:
            try:
                async with db.begin_nested():
                    n = (await db.execute(text(f"SELECT count(*) FROM {table}"))).scalar()
                    commercial_counts[table] = int(n or 0)
            except Exception:
                commercial_counts[table] = None

        blocked = bool(conflicts)
        if persist and not blocked:
            # persist journal
            meta = dict(tenant.tenant_metadata or {})
            prev = meta.get(C.BOOTSTRAP_META_KEY) or {}
            # merge ids
            for key, vals in journal.items():
                if key in {"created_by_phase_3_1", "correlation_id", "idempotency_key"}:
                    continue
                merged = list(dict.fromkeys([*(prev.get(key) or []), *(vals or [])]))
                journal[key] = merged
            journal["created_by_phase_3_1"] = True
            meta[C.BOOTSTRAP_META_KEY] = journal
            tenant.tenant_metadata = meta

            status_row = (
                await db.execute(
                    select(TenantMigrationStatus).where(
                        TenantMigrationStatus.tenant_id == FGLC_TENANT_ID,
                        TenantMigrationStatus.migration_name == C.MIGRATION_NAME,
                    )
                )
            ).scalar_one_or_none()
            if status_row is None:
                status_row = TenantMigrationStatus(
                    tenant_id=FGLC_TENANT_ID,
                    migration_name=C.MIGRATION_NAME,
                    version="3.1",
                    status=MigrationStatus.SUCCEEDED,
                    started_at=_now(),
                    completed_at=_now(),
                )
                db.add(status_row)
            else:
                status_row.status = MigrationStatus.SUCCEEDED
                status_row.completed_at = _now()

        report: dict[str, Any] = {
            "ok": not blocked,
            "blocked": blocked,
            "phase": "3.1",
            "correlation_id": correlation_id,
            "idempotency_key": idempotency_key,
            "tenant": tenant_section,
            "domains": domains_out,
            "branding": branding_section,
            "settings": settings_section,
            "subscription": subscription_section,
            "roles": roles_out,
            "users": identity_rows,
            "conflicts": conflicts,
            "owner_guaranteed": owner_guaranteed,
            "commercial_tables_touched": commercial_touched,
            "commercial_table_counts": commercial_counts,
            "tenant_id_commercial_filled": False,
            "passwords_altered": False,
            "backfill_executed": False,
            "flags": cls._flag_snapshot(),
            "audit": {
                "event": "fglc_tenant_activation_plan",
                "correlation_id": correlation_id,
                "idempotency_key": idempotency_key,
            },
        }
        report["checksum"] = _checksum(
            {
                "tenant": tenant_section,
                "domains": domains_out,
                "branding": branding_section,
                "settings": settings_section,
                "roles": [r["code"] for r in roles_out],
                "users": [u["email"] for u in identity_rows],
                "conflicts": conflicts,
            }
        )
        if persist and not blocked:
            status_row = (
                await db.execute(
                    select(TenantMigrationStatus).where(
                        TenantMigrationStatus.tenant_id == FGLC_TENANT_ID,
                        TenantMigrationStatus.migration_name == C.MIGRATION_NAME,
                    )
                )
            ).scalar_one_or_none()
            if status_row is not None:
                status_row.checksum = report["checksum"]
        return report
