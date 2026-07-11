import time
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.lot_format import apply_lot_dimension_defaults, calculate_lot_area_from_dimensions
from app.core.audit_service import AuditService
from app.models.real_estate import Development, Lot
from app.modules.data_import.constants import LotImportField
from app.modules.data_import.schemas.lot_import import (
    ImportLotsReport,
    ImportLotsResponse,
    ImportRowError,
)
from app.modules.data_import.services.column_mapper import is_empty_row, map_row
from app.modules.data_import.services.lot_import_validator import LotImportValidator


class LotImportExecutor:
    @staticmethod
    async def execute(
        db: AsyncSession,
        *,
        development_id: UUID,
        column_mapping: dict[str, str | None],
        raw_rows: list[dict[str, Any]],
        user_id: UUID | None,
    ) -> ImportLotsResponse:
        start = time.perf_counter()

        validation = await LotImportValidator.validate(
            db,
            development_id=development_id,
            column_mapping=column_mapping,
            raw_rows=raw_rows,
        )
        if not validation.valid:
            raise ValueError(
                f'Validação falhou com {validation.error_count} erro(s). Corrija antes de importar.'
            )

        development = await db.get(Development, development_id)
        existing_codes, existing_keys = await LotImportValidator._load_existing(db, development_id)

        report = ImportLotsReport()
        seen_codes: set[str] = set()
        seen_keys: set[tuple[str | None, str]] = set()

        for raw in raw_rows:
            mapped = map_row(raw, column_mapping)
            row_number = int(mapped.get('_row_number') or 0)

            if is_empty_row(mapped):
                report.ignored += 1
                continue

            code = mapped.get(LotImportField.CODE)
            block = mapped.get(LotImportField.BLOCK)
            lot_number = mapped.get(LotImportField.LOT_NUMBER)
            code_key = code.lower() if code else ''
            key = (block, lot_number)

            if code_key in seen_codes or key in seen_keys:
                report.duplicated += 1
                if code:
                    report.duplicated_codes.append(code)
                continue

            if code_key in existing_codes or key in existing_keys:
                report.duplicated += 1
                if code:
                    report.duplicated_codes.append(code)
                seen_codes.add(code_key)
                seen_keys.add(key)
                continue

            try:
                lot_payload = apply_lot_dimension_defaults({
                    'width': mapped.get(LotImportField.WIDTH),
                    'length': mapped.get(LotImportField.LENGTH),
                    'area': mapped.get(LotImportField.AREA),
                })
                lot = Lot(
                    development_id=development_id,
                    registry_number=code,
                    block=block,
                    lot_number=lot_number,
                    lot_type=mapped.get(LotImportField.LOT_TYPE) or 'residential',
                    width=lot_payload.get('width'),
                    length=lot_payload.get('length'),
                    area=Decimal(str(lot_payload['area'])),
                    price=Decimal(str(mapped[LotImportField.PRICE])),
                    status=mapped.get(LotImportField.STATUS) or 'available',
                    notes=mapped.get(LotImportField.NOTES),
                )
                db.add(lot)
                await db.flush()
                report.imported += 1
                report.imported_codes.append(code or '')
                seen_codes.add(code_key)
                seen_keys.add(key)
                existing_codes.add(code_key)
                existing_keys.add(key)
            except Exception as exc:
                report.errors += 1
                report.error_details.append(
                    ImportRowError(
                        row_number=row_number,
                        message=str(exc),
                        code=code,
                    )
                )

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        report.processing_time_ms = elapsed_ms

        await AuditService.log(
            db,
            user_id=user_id,
            action='data_import.lots',
            entity_name='development',
            entity_id=development_id,
            new_values={
                'imported': report.imported,
                'duplicated': report.duplicated,
                'ignored': report.ignored,
                'errors': report.errors,
                'processing_time_ms': elapsed_ms,
            },
        )

        return ImportLotsResponse(
            report=report,
            development_id=development_id,
            development_name=development.name if development else None,
        )
