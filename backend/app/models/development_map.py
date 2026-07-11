"""Mapa oficial do empreendimento — entidade reutilizável multi-projecto."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class DevelopmentMap(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Representa o mapa interactivo de um empreendimento (ex.: parcelamento oficial)."""

    __tablename__ = 'development_maps'
    __table_args__ = (
        UniqueConstraint('development_id', name='uq_development_maps_development_id'),
    )

    development_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('developments.id', ondelete='CASCADE'),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), default='geojson', nullable=False)
    reference_file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    lot_match_field: Mapped[str] = mapped_column(String(50), default='registry_number', nullable=False)
    viewport_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    imported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    development = relationship('Development', back_populates='development_map')
