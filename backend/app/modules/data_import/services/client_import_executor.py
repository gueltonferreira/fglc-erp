import time
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.modules.data_import.client_constants import ClientImportField
from app.modules.data_import.schemas.client_import import (
    ClientImportRowError,
    ImportClientsReport,
    ImportClientsResponse,
)
from app.modules.data_import.services.client_column_mapper import is_empty_client_row, map_client_row
from app.modules.data_import.services.client_import_validator import ClientImportValidator
from app.schemas.client import ClientCreate
from app.services.client_service import ClientService


class ClientImportExecutor:
    @staticmethod
    async def execute(
        db: AsyncSession,
        *,
        column_mapping: dict[str, str | None],
        raw_rows: list[dict[str, Any]],
        user_id: UUID | None,
    ) -> ImportClientsResponse:
        start = time.perf_counter()

        validation = await ClientImportValidator.validate(
            db,
            column_mapping=column_mapping,
            raw_rows=raw_rows,
        )
        if not validation.valid:
            raise ValueError(
                f'Validação falhou com {validation.error_count} erro(s). Corrija antes de importar.'
            )

        existing_bi, existing_nuit, existing_phones = await ClientImportValidator._load_existing(db)
        seen_bi: dict[str, int] = {}
        seen_nuit: dict[str, int] = {}
        seen_phones: dict[str, int] = {}

        report = ImportClientsReport()

        for raw in raw_rows:
            mapped = map_client_row(raw, column_mapping)
            row_number = int(mapped.get('_row_number') or 0)

            if is_empty_client_row(mapped):
                report.ignored += 1
                continue

            row_errors = ClientImportValidator._validate_row(mapped, row_number)
            if row_errors:
                report.errors += 1
                report.error_details.extend(row_errors)
                continue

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
                report.duplicated += 1
                if reason:
                    report.duplicated_values.append(f'Linha {row_number}: {reason}')
                continue

            try:
                client = await ClientService.create(
                    db,
                    ClientCreate(
                        full_name=mapped[ClientImportField.FULL_NAME],
                        phone=mapped.get(ClientImportField.PHONE),
                        document_type='BI' if mapped.get(ClientImportField.DOCUMENT_NUMBER) else None,
                        document_number=mapped.get(ClientImportField.DOCUMENT_NUMBER),
                        tax_number=mapped.get(ClientImportField.TAX_NUMBER),
                        email=mapped.get(ClientImportField.EMAIL),
                        address=mapped.get(ClientImportField.ADDRESS),
                        notes=mapped.get(ClientImportField.NOTES),
                    ),
                    user_id=user_id,
                )
                report.imported += 1
                report.imported_client_numbers.append(client.client_number)
            except Exception as exc:
                report.errors += 1
                report.error_details.append(
                    ClientImportRowError(
                        row_number=row_number,
                        message=str(exc),
                        value=mapped.get(ClientImportField.FULL_NAME),
                    )
                )

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        report.processing_time_ms = elapsed_ms

        await AuditService.log(
            db,
            user_id=user_id,
            action='data_import.clients',
            entity_name='client',
            entity_id=None,
            new_values={
                'imported': report.imported,
                'duplicated': report.duplicated,
                'ignored': report.ignored,
                'errors': report.errors,
                'processing_time_ms': elapsed_ms,
            },
        )

        return ImportClientsResponse(report=report)
