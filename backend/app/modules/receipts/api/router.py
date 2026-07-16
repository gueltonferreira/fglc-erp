from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.data_scope import forbid_foreign_record, is_own_data_scoped
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.models.real_estate import Contract, Payment, Receipt
from app.modules.receipts.schemas.receipt import ReceiptDetailResponse, ReceiptListItem
from app.modules.receipts.services.receipt_service import ReceiptService
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix='/receipts', tags=['Recibos'])


@router.get('', response_model=PaginatedResponse[ReceiptListItem])
@router.get('/', response_model=PaginatedResponse[ReceiptListItem], include_in_schema=False)
async def list_receipts(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: str | None = Query(None, max_length=100),
    auth=Depends(require_permission(PermissionCode.RECEIPTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    seller_id = auth.user.id if is_own_data_scoped(auth) else None
    items, total = await ReceiptService.list(
        db, skip=skip, limit=limit, search=search, seller_id=seller_id
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get('/{receipt_id}', response_model=ReceiptDetailResponse)
async def get_receipt(
    receipt_id: UUID,
    auth=Depends(require_permission(PermissionCode.RECEIPTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    receipt = await ReceiptService.get_by_id(db, receipt_id)
    if not receipt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Recibo não encontrado')
    if is_own_data_scoped(auth):
        seller_id = (
            await db.execute(
                select(Contract.seller_id)
                .join(Payment, Payment.contract_id == Contract.id)
                .join(Receipt, Receipt.payment_id == Payment.id)
                .where(Receipt.id == receipt_id)
            )
        ).scalar_one_or_none()
        if seller_id != auth.user.id:
            forbid_foreign_record('Acesso não autorizado a este recibo')
    return receipt
