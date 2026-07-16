"""FGLC Vila Cumbula cartography / GIS client plugin."""

from app.clients.fglc.vila_cumbula.catalog import (  # noqa: F401
    CATALOG_PATH,
    DEVELOPMENT_NAME,
    EXPECTED_LOT_COUNT,
    LOTS_PER_BLOCK,
    catalog_keys,
    is_canonical_lot,
    load_catalog,
)
from app.clients.fglc.vila_cumbula.purge import (  # noqa: F401
    ensure_vila_cumbula_production,
    purge_vila_cumbula_legacy,
)
from app.clients.fglc.vila_cumbula.sync import (  # noqa: F401
    ensure_vila_cumbula_gis,
    sync_vila_cumbula_gis,
)
