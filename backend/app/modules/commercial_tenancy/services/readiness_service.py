"""Commercial tenancy readiness catalog (Phase 2.6) — metadata only."""

from __future__ import annotations

from app.core import tenant_flags
from app.modules.commercial_tenancy.adapters import ADAPTER_REGISTRY
from app.platform.domain.entity_registry import list_scope_specs


class CommercialReadinessService:
    """Describe which commercial modules have prepared tenant adapters.

    Never mutates commercial data. Never enables production wiring.
    """

    @staticmethod
    def status() -> dict:
        adapters = [cls.readiness_metadata() for cls in ADAPTER_REGISTRY.values()]
        return {
            "phase": "2.6",
            "readiness_flag_enabled": tenant_flags.commercial_tenancy_readiness_enabled(),
            "wiring_enabled": tenant_flags.commercial_tenancy_wiring_enabled(),
            "backfill_executed": False,
            "commercial_tables_altered": False,
            "production_paths_changed": False,
            "adapters_ready": len(adapters),
            "adapters": adapters,
            "domain_strategies": list_scope_specs(),
            "notes": [
                "Adapters consume platform/domain + domain_tenancy services.",
                "FGLC commercial routers remain unwired (wiring_enabled=false).",
                "No backfill / no user / password / commercial data migration.",
            ],
        }

    @staticmethod
    def module_ready(module: str) -> bool:
        return module in ADAPTER_REGISTRY

    @staticmethod
    def covered_modules() -> list[str]:
        return sorted(ADAPTER_REGISTRY.keys())
