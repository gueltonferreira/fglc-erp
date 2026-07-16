"""Zentra Platform — reusable multi-tenant ERP core.

Zentra Core owns cross-client capabilities. Client packs live under ``app.clients``.
Real-estate domain modules under ``app.modules`` form the product vertical shared
by tenants; FGLC is the first client configuration pack.
"""

from app.platform.registry import get_active_client_id, load_client_pack

__all__ = ['get_active_client_id', 'load_client_pack']
