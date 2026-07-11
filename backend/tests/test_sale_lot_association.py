"""Regras de associação de lotes ao workflow de venda."""

from uuid import uuid4

from app.schemas.lot import LotCreate


def test_lot_create_defaults_to_available():
    payload = LotCreate(
        development_id=uuid4(),
        lot_number='001',
        area=100,
        price=50000,
    )
    assert payload.status == 'available'
