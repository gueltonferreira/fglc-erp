import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.user import User


class Lead(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'leads'
    __table_args__ = (
        Index('ix_leads_status_owner', 'status', 'owner_id', 'deleted_at'),
        Index('ix_leads_development_status', 'development_id', 'status', 'deleted_at'),
        Index('ix_leads_origin_status', 'origin', 'status', 'deleted_at'),
    )

    lead_number: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    origin: Mapped[str] = mapped_column(String(50), nullable=False)
    interest: Mapped[str | None] = mapped_column(Text, nullable=True)
    budget: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='new', nullable=False)
    development_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('developments.id', ondelete='SET NULL'),
        nullable=True,
    )
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    client_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('clients.id', ondelete='SET NULL'),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    lost_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    converted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    owner: Mapped[User | None] = relationship('User', foreign_keys=[owner_id])
    contacts: Mapped[list['CommercialContact']] = relationship(
        'CommercialContact', back_populates='lead', cascade='all, delete-orphan'
    )
    follow_ups: Mapped[list['CommercialFollowUp']] = relationship(
        'CommercialFollowUp', back_populates='lead', cascade='all, delete-orphan'
    )
    agenda_events: Mapped[list['CommercialAgendaEvent']] = relationship(
        'CommercialAgendaEvent', back_populates='lead', cascade='all, delete-orphan'
    )
    reminders: Mapped[list['CommercialReminder']] = relationship(
        'CommercialReminder', back_populates='lead', cascade='all, delete-orphan'
    )


class CommercialContact(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'commercial_contacts'
    __table_args__ = (
        Index('ix_commercial_contacts_lead_date', 'lead_id', 'contacted_at', 'deleted_at'),
    )

    lead_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('leads.id', ondelete='CASCADE'),
        nullable=False,
    )
    contact_type: Mapped[str] = mapped_column(String(30), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    contacted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )

    lead: Mapped[Lead] = relationship('Lead', back_populates='contacts')
    created_by: Mapped[User | None] = relationship('User')


class CommercialFollowUp(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'commercial_follow_ups'
    __table_args__ = (
        Index('ix_commercial_follow_ups_lead_due', 'lead_id', 'due_at', 'status', 'deleted_at'),
        Index('ix_commercial_follow_ups_assigned_due', 'assigned_to_id', 'due_at', 'status'),
    )

    lead_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('leads.id', ondelete='CASCADE'),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='pending', nullable=False)
    assigned_to_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )

    lead: Mapped[Lead] = relationship('Lead', back_populates='follow_ups')
    assigned_to: Mapped[User | None] = relationship('User', foreign_keys=[assigned_to_id])
    created_by: Mapped[User | None] = relationship('User', foreign_keys=[created_by_id])


class CommercialAgendaEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'commercial_agenda_events'
    __table_args__ = (
        Index('ix_commercial_agenda_scheduled', 'scheduled_at', 'status', 'deleted_at'),
        Index('ix_commercial_agenda_lead', 'lead_id', 'scheduled_at'),
        Index('ix_commercial_agenda_assigned', 'assigned_to_id', 'scheduled_at'),
    )

    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('leads.id', ondelete='CASCADE'),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(default=60, nullable=False)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='scheduled', nullable=False)
    assigned_to_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )

    lead: Mapped[Lead | None] = relationship('Lead', back_populates='agenda_events')
    assigned_to: Mapped[User | None] = relationship('User', foreign_keys=[assigned_to_id])
    created_by: Mapped[User | None] = relationship('User', foreign_keys=[created_by_id])


class CommercialReminder(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'commercial_reminders'
    __table_args__ = (
        Index('ix_commercial_reminders_user_due', 'user_id', 'remind_at', 'acknowledged_at'),
        Index('ix_commercial_reminders_lead', 'lead_id', 'remind_at'),
    )

    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('leads.id', ondelete='CASCADE'),
        nullable=True,
    )
    follow_up_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('commercial_follow_ups.id', ondelete='CASCADE'),
        nullable=True,
    )
    agenda_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('commercial_agenda_events.id', ondelete='CASCADE'),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    remind_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    lead: Mapped[Lead | None] = relationship('Lead', back_populates='reminders')
    user: Mapped[User] = relationship('User', foreign_keys=[user_id])
    created_by: Mapped[User | None] = relationship('User', foreign_keys=[created_by_id])
