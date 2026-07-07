from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.receipts.schemas.receipt import ReceiptDetailResponse, ReceiptListItem
from app.modules.receipts.services.receipt_service import ReceiptService
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix='/receipts', tags=['Recibos'])


@router.get('', response_model=PaginatedResponse[ReceiptListItem])
async def list_receipts(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: str | None = Query(None, max_length=100),
    _auth=Depends(require_permission(PermissionCode.RECEIPTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await ReceiptService.list(db, skip=skip, limit=limit, search=search)
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get('/{receipt_id}', response_model=ReceiptDetailResponse)
async def get_receipt(
    receipt_id: UUID,
    _auth=Depends(require_permission(PermissionCode.RECEIPTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    receipt = await ReceiptService.get_by_id(db, receipt_id)
    if not receipt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Recibo não encontrado')
    return receipt
