from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.data_scope import is_own_data_scoped
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.schemas.dashboard import DashboardStatsResponse
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix='/dashboard', tags=['Dashboard'])


@router.get('/stats', response_model=DashboardStatsResponse)
async def get_dashboard_stats(
    auth=Depends(require_permission(PermissionCode.DASHBOARD_VIEW)),
    db: AsyncSession = Depends(get_db),
) -> DashboardStatsResponse:
    owner_id = auth.user.id if is_own_data_scoped(auth) else None
    return await DashboardService.get_stats(db, owner_id=owner_id)
