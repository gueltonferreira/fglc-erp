"""Zentra Platform architecture boundaries.

This module is the documentation source of truth for what belongs where.
It is imported by tests to keep the split enforceable.
"""

from __future__ import annotations

# Capabilities that belong to Zentra Core (reusable across clients).
ZENTRA_CORE_MODULES: tuple[str, ...] = (
    'app.core.config',
    'app.core.database',
    'app.core.security',
    'app.core.permissions',
    'app.core.rbac_sync',
    'app.core.data_scope',
    'app.core.schema_sync',
    'app.core.startup_validation',
    'app.core.simple_pdf',
    'app.core.uam_constants',
    'app.models.tenant',
    'app.modules.approvals',
    'app.modules.company',
    'app.modules.notifications',
    'app.platform',
    'app.platform.tenancy',
    'app.platform.plugins',
    'app.platform.boot',
    'app.platform.invariants',
    'app.api.v1.auth',
    'app.api.v1.users',
    'app.api.v1.roles',
    'app.api.v1.audit',
)

# Real-estate product vertical shared by tenants (not OS, not FGLC-only).
ZENTRA_VERTICAL_MODULES: tuple[str, ...] = (
    'app.modules.crm',
    'app.modules.workflow',
    'app.modules.sales',
    'app.modules.deals',
    'app.modules.contracts',
    'app.modules.reservations',
    'app.modules.receipts',
    'app.modules.finance',
    'app.modules.gis',
    'app.modules.documentation',
    'app.modules.post_sale',
    'app.modules.data_import',
    'app.api.v1.developments',
    'app.api.v1.lots',
    'app.api.v1.clients',
    'app.api.v1.dashboard',
)

# FGLC client pack — branding, Vila Cumbula, protected admin seed identity.
FGLC_CLIENT_MODULES: tuple[str, ...] = (
    'app.clients.fglc',
    'app.clients.fglc.branding',
    'app.clients.fglc.lifespan',
    'app.clients.fglc.vila_cumbula',
    'app.clients.fglc.vila_cumbula.catalog',
    'app.clients.fglc.vila_cumbula.sync',
    'app.clients.fglc.vila_cumbula.purge',
)

# Files that must never import client packs (except via platform.registry).
CORE_MUST_NOT_IMPORT_CLIENT: tuple[str, ...] = (
    'app.core.schema_sync',
    'app.core.startup_validation',
    'app.core.security',
    'app.core.database',
    'app.modules.approvals.services.approval_service',
    'app.modules.approvals.services.policy_engine',
)
