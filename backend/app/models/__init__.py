from app.models.development_map import DevelopmentMap
from app.models.crm import (
    CommercialAgendaEvent,
    CommercialContact,
    CommercialFollowUp,
    CommercialReminder,
    Lead,
)
from app.models.finance import CashSession
from app.models.finance_receivables import (
    FinancialEvent,
    PaymentAllocation,
    PaymentPlanTemplate,
    Receivable,
)
from app.models.rbac import Role, RolePermission
from app.models.real_estate import (
    AuditLog,
    Client,
    Contract,
    Development,
    Document,
    Lot,
    Payment,
    Permission,
    Receipt,
    Reservation,
    UserPermission,
)
from app.models.post_sale import (
    PostSaleCharge,
    PostSaleReceipt,
    PostSaleService,
    SaleDocumentationAttachment,
    SaleDocumentationEvent,
    SaleDocumentationItem,
)
from app.models.workflow import (
    WorkflowEventLog,
    WorkflowInstance,
    WorkflowTransition,
    WorkflowTransitionDocument,
)
from app.models.user import User
from app.models.approvals import (
    ApprovalDecision,
    ApprovalDelegation,
    ApprovalEscalationLevel,
    ApprovalEscalationPath,
    ApprovalExecution,
    ApprovalOperation,
    ApprovalPolicy,
    ApprovalPolicyStep,
    ApprovalRequest,
    ApprovalRequestStep,
)
from app.models.company import CompanySettings
from app.models.notification import Notification
from app.models.finance_task import FinanceTask
from app.models.development_obligation import (
    DevelopmentFinancialObligation,
    DevelopmentObligationLotEvent,
    DevelopmentObligationPayment,
    DevelopmentObligationPaymentAttachment,
)
from app.models.settlement import (
    SettlementObligation,
    SettlementPayment,
    SettlementPaymentAttachment,
)

# ── Tenant Management (Phase 2.2) — platform tables ─────────────────────────
from app.models.global_user import GlobalUser
from app.models.tenant_domain import TenantDomain
from app.models.tenant_branding import TenantBranding
from app.models.tenant_settings import TenantSettings
from app.models.tenant_status_history import TenantStatusHistory
from app.models.tenant_invitation import TenantInvitation
from app.models.tenant_membership import TenantMembership
from app.models.tenant_rbac import (
    MembershipRole,
    TenantPermission,
    TenantRole,
    TenantRolePermission,
)
from app.models.subscription_plans import (
    PlanFeature,
    PlanLimit,
    Subscription,
    SubscriptionPlan,
    TenantFeatureOverride,
    TenantLimitOverride,
)
from app.models.tenant_usage import TenantUsage
from app.models.tenant_provisioning import TenantProvisioningJob
from app.models.tenant_migration_status import TenantMigrationStatus
from app.models.support_sessions import ImpersonationSession, SupportSession
from app.models.platform_audit import PlatformAuditLog, SecurityEvent
from app.models.legacy_identity_link import LegacyIdentityLink
from app.models.tenant_entity_association import TenantEntityAssociation

# Consolidation: existing RBAC tables represent platform-scoped principals.
from app.models.rbac import Role as PlatformRole
from app.models.real_estate import Permission as PlatformPermission
from app.models.rbac import RolePermission as PlatformRolePermission

__all__ = [
    "CommercialAgendaEvent",
    "CommercialContact",
    "CommercialFollowUp",
    "CommercialReminder",
    "Lead",
    "AuditLog",
    "CashSession",
    "CompanySettings",
    "Notification",
    "FinanceTask",
    "Tenant",
    "DevelopmentFinancialObligation",
    "DevelopmentObligationLotEvent",
    "DevelopmentObligationPayment",
    "DevelopmentObligationPaymentAttachment",
    "FinancialEvent",
    "PaymentAllocation",
    "PaymentPlanTemplate",
    "Receivable",
    "Client",
    "Contract",
    "Development",
    "DevelopmentMap",
    "Document",
    "Lot",
    "Payment",
    "Permission",
    "Receipt",
    "Reservation",
    "Role",
    "RolePermission",
    "User",
    "UserPermission",
    "PostSaleCharge",
    "PostSaleReceipt",
    "PostSaleService",
    "SaleDocumentationAttachment",
    "SaleDocumentationEvent",
    "SaleDocumentationItem",
    "WorkflowInstance",
    "WorkflowTransition",
    "WorkflowTransitionDocument",
    "WorkflowEventLog",
    "ApprovalOperation",
    "ApprovalEscalationPath",
    "ApprovalEscalationLevel",
    "ApprovalPolicy",
    "ApprovalPolicyStep",
    "ApprovalDelegation",
    "ApprovalRequest",
    "ApprovalRequestStep",
    "ApprovalDecision",
    "ApprovalExecution",
    "SettlementObligation",
    "SettlementPayment",
    "SettlementPaymentAttachment",

    # Tenant Management — platform tables
    "TenantDomain",
    "TenantBranding",
    "TenantSettings",
    "TenantStatusHistory",
    "GlobalUser",
    "TenantMembership",
    "TenantInvitation",
    "PlatformRole",
    "PlatformPermission",
    "PlatformRolePermission",
    "TenantRole",
    "TenantPermission",
    "TenantRolePermission",
    "MembershipRole",
    "SubscriptionPlan",
    "PlanFeature",
    "PlanLimit",
    "Subscription",
    "TenantFeatureOverride",
    "TenantLimitOverride",
    "TenantUsage",
    "TenantProvisioningJob",
    "TenantMigrationStatus",
    "SupportSession",
    "ImpersonationSession",
    "PlatformAuditLog",
    "SecurityEvent",
    "LegacyIdentityLink",
    "TenantEntityAssociation",
]
