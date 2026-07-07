from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import AuditLog


def _serialize_values(data: dict | None) -> dict | None:
    if data is None:
        return None
    result: dict = {}
    for key, value in data.items():
        if isinstance(value, UUID):
            result[key] = str(value)
        elif hasattr(value, 'isoformat'):
            result[key] = value.isoformat()
        elif isinstance(value, dict):
            result[key] = _serialize_values(value)
        else:
            result[key] = value
    return result


class AuditService:
    @staticmethod
    async def log(
        db: AsyncSession,
        *,
        user_id: UUID | None,
        action: str,
        entity_name: str,
        entity_id: UUID | None = None,
        old_values: dict | None = None,
        new_values: dict | None = None,
    ) -> None:
        db.add(
            AuditLog(
                user_id=user_id,
                action=action,
                entity_name=entity_name,
                entity_id=entity_id,
                old_values=_serialize_values(old_values),
                new_values=_serialize_values(new_values),
            )
        )
        await db.flush()
