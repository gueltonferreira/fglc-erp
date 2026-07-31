"""Official production lot import service — reusable for any development."""

from __future__ import annotations

import time
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.core.lot_format import apply_lot_dimension_defaults
from app.models.real_estate import Development, Lot
from app.modules.data_import.constants import LotImportField
from app.modules.data_import.schemas.lot_import import (
    ColumnMapping,
    ImportLotsReport,
    ImportLotsResponse,
    ImportRowError,
    LotImportFileResponse,
    ParseLotsResponse,
    ValidateLotsResponse,
)
from app.modules.data_import.services.column_mapper import auto_map_columns, is_empty_row, map_row
from app.modules.data_import.services.lot_geometry_parser import parse_import_geometry
from app.modules.data_import.services.lot_import_validator import LotImportValidator
from app.modules.data_import.services.tabular_io import parse_tabular_file
from app.modules.gis.services.geometry import enrich_coordinates_with_wgs84


class LotImportService:
    """Parse, pre-validate, and atomically import lot batches for any development."""

    @staticmethod
    def parse_file(content: bytes, filename: str) -> ParseLotsResponse:
        headers, rows = parse_tabular_file(content, filename)
        mapping = auto_map_columns(headers)
        return ParseLotsResponse(
            headers=headers,
            suggested_mapping=ColumnMapping(**mapping),
            total_rows=len(rows),
            rows=rows,
        )

    @staticmethod
    async def validate(
        db: AsyncSession,
        *,
        development_id: UUID,
        column_mapping: dict[str, str | None],
        raw_rows: list[dict[str, Any]],
    ) -> ValidateLotsResponse:
        return await LotImportValidator.validate(
            db,
            development_id=development_id,
            column_mapping=column_mapping,
            raw_rows=raw_rows,
        )

    @staticmethod
    async def import_lots(
        db: AsyncSession,
        *,
        development_id: UUID,
        column_mapping: dict[str, str | None],
        raw_rows: list[dict[str, Any]],
        user_id: UUID | None,
    ) -> ImportLotsResponse:
        """Pre-validate, then insert all rows in a single transaction (rollback on failure)."""
        start = time.perf_counter()
        pre_validation = await LotImportValidator.validate(
            db,
            development_id=development_id,
            column_mapping=column_mapping,
            raw_rows=raw_rows,
        )

        development = await db.get(Development, development_id)
        if development is None or development.deleted_at is not None:
            raise ValueError('Empreendimento não encontrado')

        if not pre_validation.valid:
            return ImportLotsResponse(
                report=ImportLotsReport(
                    processing_time_ms=int((time.perf_counter() - start) * 1000),
                ),
                development_id=development_id,
                development_name=development.name,
                pre_validation=pre_validation,
                committed=False,
            )

        report = ImportLotsReport()
        gis_config = development.gis_config or {}
        development_crs = gis_config.get('crs')

        try:
            async with db.begin_nested():
                for raw in raw_rows:
                    mapped = map_row(raw, column_mapping)
                    row_number = int(mapped.get('_row_number') or 0)

                    if is_empty_row(mapped):
                        report.ignored += 1
                        continue

                    lot_payload = apply_lot_dimension_defaults({
                        'width': mapped.get(LotImportField.WIDTH),
                        'length': mapped.get(LotImportField.LENGTH),
                        'area': mapped.get(LotImportField.AREA),
                    })
                    coordinates, geometry_error = parse_import_geometry(
                        mapped,
                        development_crs=development_crs,
                    )
                    if geometry_error:
                        raise ValueError(f'Linha {row_number}: {geometry_error}')
                    if coordinates:
                        coordinates = enrich_coordinates_with_wgs84(coordinates, gis_config)

                    lot = Lot(
                        development_id=development_id,
                        registry_number=mapped.get(LotImportField.CODE),
                        block=mapped.get(LotImportField.BLOCK),
                        lot_number=mapped[LotImportField.LOT_NUMBER],
                        lot_type=mapped.get(LotImportField.LOT_TYPE) or 'residential',
                        width=lot_payload.get('width'),
                        length=lot_payload.get('length'),
                        area=Decimal(str(lot_payload['area'])),
                        price=Decimal(str(mapped[LotImportField.PRICE])),
                        status=mapped.get(LotImportField.STATUS) or 'available',
                        notes=mapped.get(LotImportField.NOTES),
                        coordinates=coordinates,
                    )
                    db.add(lot)
                    await db.flush()
                    report.imported += 1
                    report.imported_codes.append(mapped.get(LotImportField.CODE) or '')

                await AuditService.log(
                    db,
                    user_id=user_id,
                    action='data_import.lots',
                    entity_name='development',
                    entity_id=development_id,
                    new_values={
                        'imported': report.imported,
                        'ignored': report.ignored,
                        'processing_time_ms': int((time.perf_counter() - start) * 1000),
                        'atomic': True,
                    },
                )
        except Exception as exc:
            await db.rollback()
            report.errors = 1
            report.error_details.append(
                ImportRowError(
                    row_number=0,
                    message=str(exc),
                )
            )
            report.processing_time_ms = int((time.perf_counter() - start) * 1000)
            return ImportLotsResponse(
                report=report,
                development_id=development_id,
                development_name=development.name,
                pre_validation=pre_validation,
                committed=False,
            )

        report.processing_time_ms = int((time.perf_counter() - start) * 1000)
        return ImportLotsResponse(
            report=report,
            development_id=development_id,
            development_name=development.name,
            pre_validation=pre_validation,
            committed=True,
        )

    @staticmethod
    async def import_file(
        db: AsyncSession,
        *,
        development_id: UUID,
        content: bytes,
        filename: str,
        user_id: UUID | None,
        column_mapping: dict[str, str | None] | None = None,
    ) -> LotImportFileResponse:
        parsed = LotImportService.parse_file(content, filename)
        mapping = column_mapping or parsed.suggested_mapping.to_dict()
        result = await LotImportService.import_lots(
            db,
            development_id=development_id,
            column_mapping=mapping,
            raw_rows=parsed.rows,
            user_id=user_id,
        )
        return LotImportFileResponse(
            headers=parsed.headers,
            suggested_mapping=parsed.suggested_mapping,
            total_rows=parsed.total_rows,
            rows=parsed.rows,
            pre_validation=result.pre_validation,
            report=result.report,
            development_id=result.development_id,
            development_name=result.development_name,
            committed=result.committed,
        )
