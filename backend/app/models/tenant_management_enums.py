"""Tenant Management enums (Phase 2.2).

Persist as strings (SQLAlchemy columns are String/VARCHAR). We keep enums as
`StrEnum` so values are JSON/DB friendly and stable.
"""

from __future__ import annotations

from enum import StrEnum


class TenantStatus(StrEnum):
    DRAFT = "DRAFT"
    PROVISIONING = "PROVISIONING"
    TRIAL = "TRIAL"
    ACTIVE = "ACTIVE"
    PAST_DUE = "PAST_DUE"
    SUSPENDED = "SUSPENDED"
    TERMINATING = "TERMINATING"
    TERMINATED = "TERMINATED"
    FAILED_PROVISIONING = "FAILED_PROVISIONING"


class DomainVerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    ERROR = "error"


class SSLStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    ERROR = "error"


class UserStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"


class MembershipStatus(StrEnum):
    INVITED = "invited"
    ACTIVE = "active"
    DISABLED = "disabled"


class SubscriptionStatus(StrEnum):
    TRIAL = "trial"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"


class ProvisioningStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    DEAD = "dead"


class MigrationStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class SupportSessionStatus(StrEnum):
    ACTIVE = "active"
    ENDED = "ended"
    EXPIRED = "expired"


class ImpersonationStatus(StrEnum):
    ACTIVE = "active"
    ENDED = "ended"
    EXPIRED = "expired"


class AuditActorType(StrEnum):
    GLOBAL_USER = "global_user"
    SUPPORT_OPERATOR = "support_operator"
    PLATFORM = "platform"


class SecuritySeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    HIGH = "high"
    CRITICAL = "critical"

