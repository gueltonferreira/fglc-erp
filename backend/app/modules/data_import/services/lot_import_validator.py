from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.lot_format import calculate_lot_area_from_dimensions
from app.models.real_estate import Development, Lot
from app.modules.data_import.constants import VALID_LOT_STATUSES, LotImportField
from app.modules.data_import.schemas.lot_import import (
    ImportRowError,
    ImportRowPreview,
    ValidateLotsResponse,
)
from app.modules.data_import.services.column_mapper import is_empty_row, map_row


class LotImportValidator:
    @staticmethod
    async def validate(
        db: AsyncSession,
        *,
        development_id: UUID,
        column_mapping: dict[str, str | None],
        raw_rows: list[dict[str, Any]],
    ) -> ValidateLotsResponse:
        development = await db.get(Development, development_id)
        if not development or development.deleted_at is not None:
            raise ValueError('Empreendimento não encontrado')

        existing_codes, existing_keys = await LotImportValidator._load_existing(db, development_id)

        errors: list[ImportRowError] = []
        preview: list[ImportRowPreview] = []
        seen_codes: dict[str, int] = {}
        seen_keys: dict[tuple[str | None, str], int] = {}
        valid_count = 0
        ignored = 0

        for raw in raw_rows:
            mapped = map_row(raw, column_mapping)
            row_number = int(mapped.get('_row_number') or 0)

            if is_empty_row(mapped):
                ignored += 1
                continue

            row_errors = LotImportValidator._validate_row(
                mapped,
                row_number,
                seen_codes,
                seen_keys,
                existing_codes,
                existing_keys,
            )
            errors.extend(row_errors)

            is_valid = len(row_errors) == 0
            if is_valid:
                valid_count += 1

            preview.append(
                ImportRowPreview(
                    row_number=row_number,
                    code=mapped.get(LotImportField.CODE),
                    block=mapped.get(LotImportField.BLOCK),
                    lot_number=mapped.get(LotImportField.LOT_NUMBER),
                    lot_type=mapped.get(LotImportField.LOT_TYPE) or 'residential',
                    width=str(mapped.get(LotImportField.WIDTH)) if mapped.get(LotImportField.WIDTH) else None,
                    length=str(mapped.get(LotImportField.LENGTH)) if mapped.get(LotImportField.LENGTH) else None,
                    area=str(mapped.get(LotImportField.AREA)) if mapped.get(LotImportField.AREA) else None,
                    price=str(mapped.get(LotImportField.PRICE)) if mapped.get(LotImportField.PRICE) else None,
                    status=mapped.get(LotImportField.STATUS) or 'available',
                    notes=mapped.get(LotImportField.NOTES),
                    valid=is_valid,
                )
            )

        return ValidateLotsResponse(
            valid=len(errors) == 0,
            total_rows=len(raw_rows) - ignored,
            valid_rows=valid_count,
            error_count=len(errors),
            errors=errors,
            preview=preview[:100],
        )

    @staticmethod
    async def _load_existing(
        db: AsyncSession, development_id: UUID
    ) -> tuple[set[str], set[tuple[str | None, str]]]:
        query = select(Lot.registry_number, Lot.block, Lot.lot_number).where(
            Lot.development_id == development_id,
            Lot.deleted_at.is_(None),
        )
        result = await db.execute(query)
        codes: set[str] = set()
        keys: set[tuple[str | None, str]] = set()
        for registry, block, lot_number in result.all():
            if registry:
                codes.add(registry.strip().lower())
            keys.add((block, lot_number))
        return codes, keys

    @staticmethod
    def _validate_row(
        mapped: dict[str, Any],
        row_number: int,
        seen_codes: dict[str, int],
        seen_keys: dict[tuple[str | None, str], int],
        existing_codes: set[str],
        existing_keys: set[tuple[str | None, str]],
    ) -> list[ImportRowError]:
        errors: list[ImportRowError] = []
        code = mapped.get(LotImportField.CODE)
        block = mapped.get(LotImportField.BLOCK)
        lot_number = mapped.get(LotImportField.LOT_NUMBER)
        width = mapped.get(LotImportField.WIDTH)
        length = mapped.get(LotImportField.LENGTH)
        area = mapped.get(LotImportField.AREA)
        price = mapped.get(LotImportField.PRICE)
        status = mapped.get(LotImportField.STATUS) or 'available'

        if not code:
            errors.append(
                ImportRowError(
                    row_number=row_number,
                    field='code',
                    message='Código é obrigatório',
                )
            )
        else:
            code_key = code.lower()
            if code_key in seen_codes:
                errors.append(
                    ImportRowError(
                        row_number=row_number,
                        field='code',
                        message=f'Código duplicado no ficheiro (linha {seen_codes[code_key]})',
                        code=code,
                    )
                )
            else:
                seen_codes[code_key] = row_number
            if code_key in existing_codes:
                errors.append(
                    ImportRowError(
                        row_number=row_number,
                        field='code',
                        message='Código já existe no empreendimento',
                        code=code,
                    )
                )

        if not lot_number:
            errors.append(
                ImportRowError(
                    row_number=row_number,
                    field='lot_number',
                    message='Número do lote é obrigatório',
                )
            )
        elif lot_number:
            key = (block, lot_number)
            if key in seen_keys:
                errors.append(
                    ImportRowError(
                        row_number=row_number,
                        field='lot_number',
                        message=f'Lote duplicado no ficheiro (linha {seen_keys[key]})',
                        code=code,
                    )
                )
            else:
                seen_keys[key] = row_number
            if key in existing_keys:
                errors.append(
                    ImportRowError(
                        row_number=row_number,
                        field='lot_number',
                        message='Quadra/Número já existe no empreendimento',
                        code=code,
                    )
                )

        if width is not None and (not isinstance(width, Decimal) or width <= 0):
            errors.append(
                ImportRowError(
                    row_number=row_number,
                    field='width',
                    message='Largura deve ser um número positivo',
                    code=code,
                )
            )
        if length is not None and (not isinstance(length, Decimal) or length <= 0):
            errors.append(
                ImportRowError(
                    row_number=row_number,
                    field='length',
                    message='Comprimento deve ser um número positivo',
                    code=code,
                )
            )

        has_dimensions = isinstance(width, Decimal) and width > 0 and isinstance(length, Decimal) and length > 0
        if has_dimensions:
            area = calculate_lot_area_from_dimensions(width, length)
        elif area is None:
            errors.append(
                ImportRowError(
                    row_number=row_number,
                    field='area',
                    message='Indique largura/comprimento ou área',
                    code=code,
                )
            )
        elif not isinstance(area, Decimal) or area <= 0:
            errors.append(
                ImportRowError(
                    row_number=row_number,
                    field='area',
                    message='Área deve ser um número positivo',
                    code=code,
                )
            )

        if price is None:
            errors.append(
                ImportRowError(
                    row_number=row_number,
                    field='price',
                    message='Preço Base é obrigatório',
                    code=code,
                )
            )
        elif not isinstance(price, Decimal) or price <= 0:
            errors.append(
                ImportRowError(
                    row_number=row_number,
                    field='price',
                    message='Preço Base deve ser um número positivo',
                    code=code,
                )
            )

        if status not in VALID_LOT_STATUSES:
            errors.append(
                ImportRowError(
                    row_number=row_number,
                    field='status',
                    message=f'Estado inválido: {status}',
                    code=code,
                )
            )

        return errors
