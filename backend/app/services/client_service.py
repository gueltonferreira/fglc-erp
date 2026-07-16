from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.core.data_scope import owned_client_ids_query
from app.core.sequence import allocate_next_code
from app.models.real_estate import Client
from app.schemas.client import ClientCreate, ClientUpdate


class ClientService:
    @staticmethod
    def _active(query):
        return query.where(Client.deleted_at.is_(None))

    @staticmethod
    async def list(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        search: str | None = None,
        owner_id: UUID | None = None,
    ):
        query = select(Client).order_by(Client.full_name)
        query = ClientService._active(query)
        if owner_id:
            owned = owned_client_ids_query(owner_id).subquery()
            query = query.where(Client.id.in_(select(owned.c.client_id)))
        if search:
            term = f'%{search.strip()}%'
            query = query.where(
                Client.full_name.ilike(term)
                | Client.client_number.ilike(term)
                | Client.email.ilike(term)
            )
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        return result.scalars().all(), total

    @staticmethod
    async def get_by_id(db: AsyncSession, client_id: UUID) -> Client | None:
        query = ClientService._active(select(Client).where(Client.id == client_id))
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_number(db: AsyncSession, client_number: str) -> Client | None:
        query = ClientService._active(select(Client).where(Client.client_number == client_number))
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def number_taken(db: AsyncSession, client_number: str) -> bool:
        """True if the number exists for any row (including soft-deleted)."""
        result = await db.execute(
            select(Client.id).where(Client.client_number == client_number).limit(1)
        )
        return result.scalar_one_or_none() is not None

    @staticmethod
    async def _next_client_number(db: AsyncSession) -> str:
        return await allocate_next_code(
            db,
            table='clients',
            column='client_number',
            regex=r'^CLI-([0-9]+)$',
            format_spec='CLI-{n:04d}',
            lock_key=41001,
        )

    @staticmethod
    async def create(db: AsyncSession, data: ClientCreate, *, user_id: UUID | None = None) -> Client:
        payload = data.model_dump()
        if not payload.get('client_number'):
            payload['client_number'] = await ClientService._next_client_number(db)
        if payload.get('email') is not None:
            payload['email'] = str(payload['email']).lower()
        client = Client(**payload)
        db.add(client)
        await db.flush()
        await db.refresh(client)
        await AuditService.log(
            db,
            user_id=user_id,
            action='client.create',
            entity_name='client',
            entity_id=client.id,
            new_values={'client_number': client.client_number, 'full_name': client.full_name},
        )
        return client

    @staticmethod
    async def update(
        db: AsyncSession,
        client: Client,
        data: ClientUpdate,
        *,
        user_id: UUID | None = None,
    ) -> Client:
        updates = data.model_dump(exclude_unset=True)
        if 'email' in updates and updates['email'] is not None:
            updates['email'] = str(updates['email']).lower()
        for field, value in updates.items():
            setattr(client, field, value)
        await db.flush()
        await db.refresh(client)
        await AuditService.log(
            db,
            user_id=user_id,
            action='client.update',
            entity_name='client',
            entity_id=client.id,
            new_values={'updates': list(updates.keys())},
        )
        return client

    @staticmethod
    async def soft_delete(db: AsyncSession, client: Client, *, user_id: UUID | None = None) -> None:
        client.soft_delete()
        await AuditService.log(
            db,
            user_id=user_id,
            action='client.delete',
            entity_name='client',
            entity_id=client.id,
            old_values={'client_number': client.client_number},
        )
        await db.flush()
