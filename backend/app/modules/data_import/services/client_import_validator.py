import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Client
from app.modules.data_import.client_constants import ClientImportField
from app.modules.data_import.schemas.client_import import (
    ClientImportRowError,
    ClientImportRowPreview,
    ValidateClientsResponse,
)
from app.modules.data_import.services.client_column_mapper import (
    is_empty_client_row,
    map_client_row,
    normalize_identity,
    normalize_phone,
)

_EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


class ClientImportValidator:
    @staticmethod
    async def validate(
        db: AsyncSession,
        *,
        column_mapping: dict[str, str | None],
        raw_rows: list[dict[str, Any]],
    ) -> ValidateClientsResponse:
        existing_bi, existing_nuit, existing_phones = await ClientImportValidator._load_existing(db)

        errors: list[ClientImportRowError] = []
        preview: list[ClientImportRowPreview] = []
        seen_bi: dict[str, int] = {}
        seen_nuit: dict[str, int] = {}
        seen_phones: dict[str, int] = {}
        valid_count = 0
        duplicate_count = 0
        ignored = 0

        for raw in raw_rows:
            mapped = map_client_row(raw, column_mapping)
            row_number = int(mapped.get('_row_number') or 0)

            if is_empty_client_row(mapped):
                ignored += 1
                continue

            row_errors = ClientImportValidator._validate_row(mapped, row_number)
            errors.extend(row_errors)

            duplicate, reason = ClientImportValidator._duplicate_reason(
                mapped,
                row_number,
                seen_bi,
                seen_nuit,
                seen_phones,
                existing_bi,
                existing_nuit,
                existing_phones,
            )
            if duplicate:
                duplicate_count += 1

            is_valid = len(row_errors) == 0 and not duplicate
            if is_valid:
                valid_count += 1

            preview.append(
                ClientImportRowPreview(
                    row_number=row_number,
                    full_name=mapped.get(ClientImportField.FULL_NAME),
                    phone=mapped.get(ClientImportField.PHONE),
                    document_number=mapped.get(ClientImportField.DOCUMENT_NUMBER),
                    tax_number=mapped.get(ClientImportField.TAX_NUMBER),
                    email=mapped.get(ClientImportField.EMAIL),
                    address=mapped.get(ClientImportField.ADDRESS),
                    notes=mapped.get(ClientImportField.NOTES),
                    valid=is_valid,
                    duplicate=duplicate,
                    duplicate_reason=reason,
                )
            )

        return ValidateClientsResponse(
            valid=len(errors) == 0,
            total_rows=len(raw_rows) - ignored,
            valid_rows=valid_count,
            duplicate_rows=duplicate_count,
            error_count=len(errors),
            errors=errors,
            preview=preview[:100],
        )

    @staticmethod
    async def _load_existing(
        db: AsyncSession,
    ) -> tuple[set[str], set[str], set[str]]:
        result = await db.execute(
            select(Client.document_number, Client.tax_number, Client.phone).where(
                Client.deleted_at.is_(None)
            )
        )
        bi: set[str] = set()
        nuit: set[str] = set()
        phones: set[str] = set()
        for document_number, tax_number, phone in result.all():
            if key := normalize_identity(document_number):
                bi.add(key)
            if key := normalize_identity(tax_number):
                nuit.add(key)
            if key := normalize_phone(phone):
                phones.add(key)
        return bi, nuit, phones

    @staticmethod
    def _validate_row(mapped: dict[str, Any], row_number: int) -> list[ClientImportRowError]:
        errors: list[ClientImportRowError] = []
        full_name = mapped.get(ClientImportField.FULL_NAME)
        email = mapped.get(ClientImportField.EMAIL)

        if not full_name or len(full_name.strip()) < 2:
            errors.append(
                ClientImportRowError(
                    row_number=row_number,
                    field='full_name',
                    message='Nome é obrigatório (mínimo 2 caracteres)',
                )
            )

        if email and not _EMAIL_RE.match(email):
            errors.append(
                ClientImportRowError(
                    row_number=row_number,
                    field='email',
                    message='Email inválido',
                    value=email,
                )
            )

        return errors

    @staticmethod
    def _duplicate_reason(
        mapped: dict[str, Any],
        row_number: int,
        seen_bi: dict[str, int],
        seen_nuit: dict[str, int],
        seen_phones: dict[str, int],
        existing_bi: set[str],
        existing_nuit: set[str],
        existing_phones: set[str],
    ) -> tuple[bool, str | None]:
        bi = normalize_identity(mapped.get(ClientImportField.DOCUMENT_NUMBER))
        nuit = normalize_identity(mapped.get(ClientImportField.TAX_NUMBER))
        phone = normalize_phone(mapped.get(ClientImportField.PHONE))

        if bi:
            if bi in seen_bi:
                return True, f'BI duplicado no ficheiro (linha {seen_bi[bi]})'
            if bi in existing_bi:
                return True, 'BI já existe na base de dados'
            seen_bi[bi] = row_number

        if nuit:
            if nuit in seen_nuit:
                return True, f'NUIT duplicado no ficheiro (linha {seen_nuit[nuit]})'
            if nuit in existing_nuit:
                return True, 'NUIT já existe na base de dados'
            seen_nuit[nuit] = row_number

        if phone:
            if phone in seen_phones:
                return True, f'Telefone duplicado no ficheiro (linha {seen_phones[phone]})'
            if phone in existing_phones:
                return True, 'Telefone já existe na base de dados'
            seen_phones[phone] = row_number

        return False, None
