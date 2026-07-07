from enum import StrEnum


class LeadStatus(StrEnum):
    NEW = 'new'
    CONTACTED = 'contacted'
    VISIT_SCHEDULED = 'visit_scheduled'
    NEGOTIATION = 'negotiation'
    RESERVATION = 'reservation'
    CONVERTED = 'converted'
    LOST = 'lost'


LEAD_STATUS_LABELS: dict[str, str] = {
    LeadStatus.NEW: 'Novo',
    LeadStatus.CONTACTED: 'Contactado',
    LeadStatus.VISIT_SCHEDULED: 'Visita Agendada',
    LeadStatus.NEGOTIATION: 'Negociação',
    LeadStatus.RESERVATION: 'Reserva',
    LeadStatus.CONVERTED: 'Convertido',
    LeadStatus.LOST: 'Perdido',
}

LEAD_PIPELINE_ORDER: list[str] = [
    LeadStatus.NEW,
    LeadStatus.CONTACTED,
    LeadStatus.VISIT_SCHEDULED,
    LeadStatus.NEGOTIATION,
    LeadStatus.RESERVATION,
    LeadStatus.CONVERTED,
    LeadStatus.LOST,
]


class LeadOrigin(StrEnum):
    WEBSITE = 'website'
    REFERRAL = 'referral'
    WALK_IN = 'walk_in'
    SOCIAL_MEDIA = 'social_media'
    PHONE = 'phone'
    EVENT = 'event'
    OTHER = 'other'


LEAD_ORIGIN_LABELS: dict[str, str] = {
    LeadOrigin.WEBSITE: 'Website',
    LeadOrigin.REFERRAL: 'Referência',
    LeadOrigin.WALK_IN: 'Presencial',
    LeadOrigin.SOCIAL_MEDIA: 'Redes Sociais',
    LeadOrigin.PHONE: 'Telefone',
    LeadOrigin.EVENT: 'Evento',
    LeadOrigin.OTHER: 'Outro',
}


class ContactType(StrEnum):
    CALL = 'call'
    EMAIL = 'email'
    VISIT = 'visit'
    WHATSAPP = 'whatsapp'
    MEETING = 'meeting'
    OTHER = 'other'


class FollowUpStatus(StrEnum):
    PENDING = 'pending'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'


class AgendaEventType(StrEnum):
    VISIT = 'visit'
    CALL = 'call'
    MEETING = 'meeting'
    PRESENTATION = 'presentation'


class AgendaEventStatus(StrEnum):
    SCHEDULED = 'scheduled'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'
