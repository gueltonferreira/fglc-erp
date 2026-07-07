"""Testes do módulo Cliente (Release 0.1)."""

from app.schemas.client import ClientCreate


def test_client_create_schema_normalizes_email_field():
    payload = ClientCreate(
        client_number='CLI-0001',
        full_name='João Silva',
        email='JOAO@example.com',
    )
    assert payload.email == 'JOAO@example.com'
