from enum import StrEnum


class RoleCode(StrEnum):
    ADMINISTRADOR = "administrador"
    DIRETOR = "diretor"
    GERENTE = "gerente"
    COMERCIAL = "comercial"
    FINANCEIRO = "financeiro"
    JURIDICO = "juridico"
    CAIXA = "caixa"


class PermissionCode(StrEnum):
    DASHBOARD_VIEW = "dashboard.view"

    USERS_VIEW = "users.view"
    USERS_CREATE = "users.create"
    USERS_UPDATE = "users.update"
    USERS_DELETE = "users.delete"
    ROLES_MANAGE = "roles.manage"

    DEVELOPMENTS_VIEW = "developments.view"
    DEVELOPMENTS_CREATE = "developments.create"
    DEVELOPMENTS_UPDATE = "developments.update"
    DEVELOPMENTS_DELETE = "developments.delete"

    CLIENTS_VIEW = "clients.view"
    CLIENTS_CREATE = "clients.create"
    CLIENTS_UPDATE = "clients.update"
    CLIENTS_DELETE = "clients.delete"

    LEADS_VIEW = "leads.view"
    LEADS_CREATE = "leads.create"
    LEADS_UPDATE = "leads.update"
    LEADS_DELETE = "leads.delete"
    LEADS_CONVERT = "leads.convert"

    CRM_AGENDA_VIEW = "crm.agenda.view"
    CRM_AGENDA_MANAGE = "crm.agenda.manage"
    CRM_CONTACTS_VIEW = "crm.contacts.view"
    CRM_CONTACTS_CREATE = "crm.contacts.create"
    CRM_FOLLOW_UPS_VIEW = "crm.follow_ups.view"
    CRM_FOLLOW_UPS_MANAGE = "crm.follow_ups.manage"
    CRM_REMINDERS_VIEW = "crm.reminders.view"
    CRM_REMINDERS_MANAGE = "crm.reminders.manage"

    LOTS_VIEW = "lots.view"
    LOTS_CREATE = "lots.create"
    LOTS_UPDATE = "lots.update"
    LOTS_DELETE = "lots.delete"

    MAP_VIEW = "map.view"

    CONTRACTS_VIEW = "contracts.view"
    CONTRACTS_CREATE = "contracts.create"
    CONTRACTS_UPDATE = "contracts.update"
    CONTRACTS_CANCEL = "contracts.cancel"

    RECEIVABLES_VIEW = "receivables.view"

    CASH_VIEW = "cash.view"
    CASH_OPEN = "cash.open"
    CASH_CLOSE = "cash.close"

    PAYMENTS_VIEW = "payments.view"
    PAYMENTS_CREATE = "payments.create"
    PAYMENTS_UPDATE = "payments.update"
    PAYMENTS_REVERSE = "payments.reverse"

    RECEIPTS_VIEW = "receipts.view"
    RECEIPTS_CREATE = "receipts.create"
    RECEIPTS_CANCEL = "receipts.cancel"

    DOCUMENTS_VIEW = "documents.view"
    DOCUMENTS_CREATE = "documents.create"
    DOCUMENTS_EDIT = "documents.edit"
    DOCUMENTS_ISSUE = "documents.issue"
    DOCUMENTS_UPLOAD = "documents.upload"
    DOCUMENTS_DELETE = "documents.delete"

    SERVICES_VIEW = "services.view"
    SERVICES_CREATE = "services.create"
    SERVICES_EDIT = "services.edit"
    SERVICES_CLOSE = "services.close"

    REPORTS_VIEW = "reports.view"
    SETTINGS_VIEW = "settings.view"

    AUDIT_VIEW = "audit.view"

    WORKFLOW_SALES_VIEW = "workflow.sales.view"
    WORKFLOW_SALES_CREATE = "workflow.sales.create"
    WORKFLOW_SALES_TRANSITION = "workflow.sales.transition"
    WORKFLOW_SALES_TRANSITION_FINANCIAL = "workflow.sales.transition.financial"
    WORKFLOW_SALES_TRANSITION_LEGAL = "workflow.sales.transition.legal"
    WORKFLOW_SALES_TRANSITION_DELIVERY = "workflow.sales.transition.delivery"
    WORKFLOW_SALES_CANCEL = "workflow.sales.cancel"

    DEALS_VIEW = "deals.view"

    RESERVATIONS_VIEW = "reservations.view"
    RESERVATIONS_CREATE = "reservations.create"
    RESERVATIONS_CANCEL = "reservations.cancel"

    DATA_IMPORT_VIEW = "data_import.view"
    DATA_IMPORT_EXECUTE = "data_import.execute"


PERMISSION_DEFINITIONS: list[dict[str, str]] = [
    {"code": PermissionCode.DASHBOARD_VIEW, "name": "Ver dashboard", "module": "dashboard"},
    {"code": PermissionCode.USERS_VIEW, "name": "Ver utilizadores", "module": "users"},
    {"code": PermissionCode.USERS_CREATE, "name": "Criar utilizadores", "module": "users"},
    {"code": PermissionCode.USERS_UPDATE, "name": "Editar utilizadores", "module": "users"},
    {"code": PermissionCode.USERS_DELETE, "name": "Eliminar utilizadores", "module": "users"},
    {"code": PermissionCode.ROLES_MANAGE, "name": "Gerir perfis e permissoes", "module": "roles"},
    {"code": PermissionCode.DEVELOPMENTS_VIEW, "name": "Ver empreendimentos", "module": "developments"},
    {"code": PermissionCode.DEVELOPMENTS_CREATE, "name": "Criar empreendimentos", "module": "developments"},
    {"code": PermissionCode.DEVELOPMENTS_UPDATE, "name": "Editar empreendimentos", "module": "developments"},
    {"code": PermissionCode.DEVELOPMENTS_DELETE, "name": "Eliminar empreendimentos", "module": "developments"},
    {"code": PermissionCode.CLIENTS_VIEW, "name": "Ver clientes", "module": "clients"},
    {"code": PermissionCode.CLIENTS_CREATE, "name": "Criar clientes", "module": "clients"},
    {"code": PermissionCode.CLIENTS_UPDATE, "name": "Editar clientes", "module": "clients"},
    {"code": PermissionCode.CLIENTS_DELETE, "name": "Eliminar clientes", "module": "clients"},
    {"code": PermissionCode.LEADS_VIEW, "name": "Ver leads", "module": "crm"},
    {"code": PermissionCode.LEADS_CREATE, "name": "Criar leads", "module": "crm"},
    {"code": PermissionCode.LEADS_UPDATE, "name": "Editar leads", "module": "crm"},
    {"code": PermissionCode.LEADS_DELETE, "name": "Eliminar leads", "module": "crm"},
    {"code": PermissionCode.LEADS_CONVERT, "name": "Converter lead em cliente", "module": "crm"},
    {"code": PermissionCode.CRM_AGENDA_VIEW, "name": "Ver agenda comercial", "module": "crm"},
    {"code": PermissionCode.CRM_AGENDA_MANAGE, "name": "Gerir agenda comercial", "module": "crm"},
    {"code": PermissionCode.CRM_CONTACTS_VIEW, "name": "Ver historico de contactos", "module": "crm"},
    {"code": PermissionCode.CRM_CONTACTS_CREATE, "name": "Registar contactos", "module": "crm"},
    {"code": PermissionCode.CRM_FOLLOW_UPS_VIEW, "name": "Ver follow-ups", "module": "crm"},
    {"code": PermissionCode.CRM_FOLLOW_UPS_MANAGE, "name": "Gerir follow-ups", "module": "crm"},
    {"code": PermissionCode.CRM_REMINDERS_VIEW, "name": "Ver lembretes", "module": "crm"},
    {"code": PermissionCode.CRM_REMINDERS_MANAGE, "name": "Gerir lembretes", "module": "crm"},
    {"code": PermissionCode.LOTS_VIEW, "name": "Ver lotes", "module": "lots"},
    {"code": PermissionCode.LOTS_CREATE, "name": "Criar lotes", "module": "lots"},
    {"code": PermissionCode.LOTS_UPDATE, "name": "Editar lotes", "module": "lots"},
    {"code": PermissionCode.LOTS_DELETE, "name": "Eliminar lotes", "module": "lots"},
    {"code": PermissionCode.MAP_VIEW, "name": "Ver mapa", "module": "map"},
    {"code": PermissionCode.CONTRACTS_VIEW, "name": "Ver contratos", "module": "contracts"},
    {"code": PermissionCode.CONTRACTS_CREATE, "name": "Criar contratos", "module": "contracts"},
    {"code": PermissionCode.CONTRACTS_UPDATE, "name": "Editar contratos", "module": "contracts"},
    {"code": PermissionCode.CONTRACTS_CANCEL, "name": "Cancelar contratos", "module": "contracts"},
    {"code": PermissionCode.RECEIVABLES_VIEW, "name": "Ver recebimentos", "module": "receivables"},
    {"code": PermissionCode.CASH_VIEW, "name": "Ver caixa", "module": "cash"},
    {"code": PermissionCode.CASH_OPEN, "name": "Abrir caixa", "module": "cash"},
    {"code": PermissionCode.CASH_CLOSE, "name": "Fechar caixa", "module": "cash"},
    {"code": PermissionCode.PAYMENTS_VIEW, "name": "Ver pagamentos", "module": "payments"},
    {"code": PermissionCode.PAYMENTS_CREATE, "name": "Registar pagamentos", "module": "payments"},
    {"code": PermissionCode.PAYMENTS_UPDATE, "name": "Editar pagamentos", "module": "payments"},
    {"code": PermissionCode.PAYMENTS_REVERSE, "name": "Estornar pagamentos", "module": "payments"},
    {"code": PermissionCode.RECEIPTS_VIEW, "name": "Ver recibos", "module": "receipts"},
    {"code": PermissionCode.RECEIPTS_CREATE, "name": "Emitir recibos", "module": "receipts"},
    {"code": PermissionCode.RECEIPTS_CANCEL, "name": "Cancelar recibos", "module": "receipts"},
    {"code": PermissionCode.DOCUMENTS_VIEW, "name": "Ver documentos", "module": "documents"},
    {"code": PermissionCode.DOCUMENTS_CREATE, "name": "Criar documentos comerciais", "module": "documents"},
    {"code": PermissionCode.DOCUMENTS_EDIT, "name": "Editar documentos comerciais", "module": "documents"},
    {"code": PermissionCode.DOCUMENTS_ISSUE, "name": "Emitir documentos comerciais", "module": "documents"},
    {"code": PermissionCode.DOCUMENTS_UPLOAD, "name": "Carregar documentos", "module": "documents"},
    {"code": PermissionCode.DOCUMENTS_DELETE, "name": "Eliminar documentos", "module": "documents"},
    {"code": PermissionCode.SERVICES_VIEW, "name": "Ver servicos pos-venda", "module": "services"},
    {"code": PermissionCode.SERVICES_CREATE, "name": "Criar servicos pos-venda", "module": "services"},
    {"code": PermissionCode.SERVICES_EDIT, "name": "Editar servicos pos-venda", "module": "services"},
    {"code": PermissionCode.SERVICES_CLOSE, "name": "Concluir servicos pos-venda", "module": "services"},
    {"code": PermissionCode.REPORTS_VIEW, "name": "Ver relatorios", "module": "reports"},
    {"code": PermissionCode.SETTINGS_VIEW, "name": "Ver configuracoes", "module": "settings"},
    {"code": PermissionCode.AUDIT_VIEW, "name": "Ver auditoria", "module": "audit"},
    {"code": PermissionCode.WORKFLOW_SALES_VIEW, "name": "Ver fluxos de venda", "module": "workflow"},
    {"code": PermissionCode.WORKFLOW_SALES_CREATE, "name": "Iniciar fluxos de venda", "module": "workflow"},
    {"code": PermissionCode.WORKFLOW_SALES_TRANSITION, "name": "Transicionar fluxos de venda", "module": "workflow"},
    {
        "code": PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL,
        "name": "Transicionar estados financeiros do fluxo",
        "module": "workflow",
    },
    {
        "code": PermissionCode.WORKFLOW_SALES_TRANSITION_LEGAL,
        "name": "Transicionar estados juridicos do fluxo",
        "module": "workflow",
    },
    {
        "code": PermissionCode.WORKFLOW_SALES_TRANSITION_DELIVERY,
        "name": "Transicionar estados de entrega do fluxo",
        "module": "workflow",
    },
    {"code": PermissionCode.WORKFLOW_SALES_CANCEL, "name": "Cancelar fluxos de venda", "module": "workflow"},
    {"code": PermissionCode.DEALS_VIEW, "name": "Ver negocios", "module": "deals"},
    {"code": PermissionCode.RESERVATIONS_VIEW, "name": "Ver reservas", "module": "reservations"},
    {"code": PermissionCode.RESERVATIONS_CREATE, "name": "Criar reservas", "module": "reservations"},
    {"code": PermissionCode.RESERVATIONS_CANCEL, "name": "Cancelar reservas", "module": "reservations"},
    {"code": PermissionCode.DATA_IMPORT_VIEW, "name": "Ver importacao de dados", "module": "data_import"},
    {"code": PermissionCode.DATA_IMPORT_EXECUTE, "name": "Executar importacao de dados", "module": "data_import"},
]

ROLE_DEFINITIONS: list[dict[str, str]] = [
    {
        "code": RoleCode.ADMINISTRADOR,
        "name": "Administrador",
        "description": "Acesso total ao sistema",
    },
    {
        "code": RoleCode.DIRETOR,
        "name": "Diretor",
        "description": "Supervisao executiva e aprovacoes finais",
    },
    {
        "code": RoleCode.GERENTE,
        "name": "Gerente",
        "description": "Gestao operacional e supervisao",
    },
    {
        "code": RoleCode.COMERCIAL,
        "name": "Comercial",
        "description": "Gestao comercial de clientes, lotes e negocios",
    },
    {
        "code": RoleCode.FINANCEIRO,
        "name": "Financeiro",
        "description": "Gestao de entradas, prestacoes e quitacoes",
    },
    {
        "code": RoleCode.JURIDICO,
        "name": "Juridico",
        "description": "Formalizacao de contratos e documentacao legal",
    },
    {
        "code": RoleCode.CAIXA,
        "name": "Caixa",
        "description": "Registo de pagamentos e emissao de recibos",
    },
]

ROLE_PERMISSIONS: dict[RoleCode, list[PermissionCode]] = {
    RoleCode.ADMINISTRADOR: list(PermissionCode),
    RoleCode.DIRETOR: [],  # preenchido abaixo via GERENTE +
    RoleCode.GERENTE: [
        PermissionCode.DASHBOARD_VIEW,
        PermissionCode.USERS_VIEW,
        PermissionCode.DEVELOPMENTS_VIEW,
        PermissionCode.DEVELOPMENTS_CREATE,
        PermissionCode.DEVELOPMENTS_UPDATE,
        PermissionCode.CLIENTS_VIEW,
        PermissionCode.CLIENTS_CREATE,
        PermissionCode.CLIENTS_UPDATE,
        PermissionCode.CLIENTS_DELETE,
        PermissionCode.LEADS_VIEW,
        PermissionCode.LEADS_CREATE,
        PermissionCode.LEADS_UPDATE,
        PermissionCode.LEADS_DELETE,
        PermissionCode.LEADS_CONVERT,
        PermissionCode.CRM_AGENDA_VIEW,
        PermissionCode.CRM_AGENDA_MANAGE,
        PermissionCode.CRM_CONTACTS_VIEW,
        PermissionCode.CRM_CONTACTS_CREATE,
        PermissionCode.CRM_FOLLOW_UPS_VIEW,
        PermissionCode.CRM_FOLLOW_UPS_MANAGE,
        PermissionCode.CRM_REMINDERS_VIEW,
        PermissionCode.CRM_REMINDERS_MANAGE,
        PermissionCode.LOTS_VIEW,
        PermissionCode.LOTS_CREATE,
        PermissionCode.LOTS_UPDATE,
        PermissionCode.LOTS_DELETE,
        PermissionCode.MAP_VIEW,
        PermissionCode.CONTRACTS_VIEW,
        PermissionCode.CONTRACTS_CREATE,
        PermissionCode.CONTRACTS_UPDATE,
        PermissionCode.CONTRACTS_CANCEL,
        PermissionCode.RECEIVABLES_VIEW,
        PermissionCode.CASH_VIEW,
        PermissionCode.CASH_OPEN,
        PermissionCode.CASH_CLOSE,
        PermissionCode.PAYMENTS_VIEW,
        PermissionCode.PAYMENTS_CREATE,
        PermissionCode.PAYMENTS_UPDATE,
        PermissionCode.PAYMENTS_REVERSE,
        PermissionCode.RECEIPTS_VIEW,
        PermissionCode.RECEIPTS_CREATE,
        PermissionCode.RECEIPTS_CANCEL,
        PermissionCode.DOCUMENTS_VIEW,
        PermissionCode.DOCUMENTS_CREATE,
        PermissionCode.DOCUMENTS_EDIT,
        PermissionCode.DOCUMENTS_ISSUE,
        PermissionCode.DOCUMENTS_UPLOAD,
        PermissionCode.DOCUMENTS_DELETE,
        PermissionCode.SERVICES_VIEW,
        PermissionCode.SERVICES_CREATE,
        PermissionCode.SERVICES_EDIT,
        PermissionCode.SERVICES_CLOSE,
        PermissionCode.REPORTS_VIEW,
        PermissionCode.SETTINGS_VIEW,
        PermissionCode.AUDIT_VIEW,
        PermissionCode.WORKFLOW_SALES_VIEW,
        PermissionCode.WORKFLOW_SALES_CREATE,
        PermissionCode.WORKFLOW_SALES_TRANSITION,
        PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL,
        PermissionCode.WORKFLOW_SALES_TRANSITION_LEGAL,
        PermissionCode.WORKFLOW_SALES_TRANSITION_DELIVERY,
        PermissionCode.WORKFLOW_SALES_CANCEL,
        PermissionCode.DEALS_VIEW,
        PermissionCode.RESERVATIONS_VIEW,
        PermissionCode.RESERVATIONS_CREATE,
        PermissionCode.RESERVATIONS_CANCEL,
        PermissionCode.DATA_IMPORT_VIEW,
        PermissionCode.DATA_IMPORT_EXECUTE,
    ],
    RoleCode.COMERCIAL: [
        PermissionCode.DASHBOARD_VIEW,
        PermissionCode.DEVELOPMENTS_VIEW,
        PermissionCode.CLIENTS_VIEW,
        PermissionCode.CLIENTS_CREATE,
        PermissionCode.CLIENTS_UPDATE,
        PermissionCode.LEADS_VIEW,
        PermissionCode.LEADS_CREATE,
        PermissionCode.LEADS_UPDATE,
        PermissionCode.LEADS_CONVERT,
        PermissionCode.CRM_AGENDA_VIEW,
        PermissionCode.CRM_AGENDA_MANAGE,
        PermissionCode.CRM_CONTACTS_VIEW,
        PermissionCode.CRM_CONTACTS_CREATE,
        PermissionCode.CRM_FOLLOW_UPS_VIEW,
        PermissionCode.CRM_FOLLOW_UPS_MANAGE,
        PermissionCode.CRM_REMINDERS_VIEW,
        PermissionCode.CRM_REMINDERS_MANAGE,
        PermissionCode.LOTS_VIEW,
        PermissionCode.LOTS_CREATE,
        PermissionCode.LOTS_UPDATE,
        PermissionCode.MAP_VIEW,
        PermissionCode.CONTRACTS_VIEW,
        PermissionCode.CONTRACTS_CREATE,
        PermissionCode.CONTRACTS_UPDATE,
        PermissionCode.RECEIVABLES_VIEW,
        PermissionCode.PAYMENTS_VIEW,
        PermissionCode.PAYMENTS_CREATE,
        PermissionCode.RECEIPTS_VIEW,
        PermissionCode.DOCUMENTS_VIEW,
        PermissionCode.DOCUMENTS_CREATE,
        PermissionCode.DOCUMENTS_EDIT,
        PermissionCode.DOCUMENTS_UPLOAD,
        PermissionCode.SERVICES_VIEW,
        PermissionCode.SERVICES_CREATE,
        PermissionCode.REPORTS_VIEW,
        PermissionCode.WORKFLOW_SALES_VIEW,
        PermissionCode.WORKFLOW_SALES_CREATE,
        PermissionCode.WORKFLOW_SALES_TRANSITION,
        PermissionCode.WORKFLOW_SALES_TRANSITION_DELIVERY,
        PermissionCode.DEALS_VIEW,
        PermissionCode.RESERVATIONS_VIEW,
        PermissionCode.RESERVATIONS_CREATE,
        PermissionCode.RESERVATIONS_CANCEL,
    ],
    RoleCode.CAIXA: [
        PermissionCode.DASHBOARD_VIEW,
        PermissionCode.CONTRACTS_VIEW,
        PermissionCode.RECEIVABLES_VIEW,
        PermissionCode.CASH_VIEW,
        PermissionCode.CASH_OPEN,
        PermissionCode.CASH_CLOSE,
        PermissionCode.PAYMENTS_VIEW,
        PermissionCode.PAYMENTS_CREATE,
        PermissionCode.PAYMENTS_UPDATE,
        PermissionCode.PAYMENTS_REVERSE,
        PermissionCode.RECEIPTS_VIEW,
        PermissionCode.RECEIPTS_CREATE,
        PermissionCode.REPORTS_VIEW,
        PermissionCode.DOCUMENTS_VIEW,
        PermissionCode.WORKFLOW_SALES_VIEW,
        PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL,
    ],
    RoleCode.FINANCEIRO: [
        PermissionCode.DASHBOARD_VIEW,
        PermissionCode.CONTRACTS_VIEW,
        PermissionCode.RECEIVABLES_VIEW,
        PermissionCode.PAYMENTS_VIEW,
        PermissionCode.PAYMENTS_CREATE,
        PermissionCode.PAYMENTS_UPDATE,
        PermissionCode.PAYMENTS_REVERSE,
        PermissionCode.RECEIPTS_VIEW,
        PermissionCode.RECEIPTS_CREATE,
        PermissionCode.REPORTS_VIEW,
        PermissionCode.WORKFLOW_SALES_VIEW,
        PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL,
    ],
    RoleCode.JURIDICO: [
        PermissionCode.DASHBOARD_VIEW,
        PermissionCode.CONTRACTS_VIEW,
        PermissionCode.CONTRACTS_UPDATE,
        PermissionCode.DOCUMENTS_VIEW,
        PermissionCode.DOCUMENTS_CREATE,
        PermissionCode.DOCUMENTS_EDIT,
        PermissionCode.DOCUMENTS_ISSUE,
        PermissionCode.DOCUMENTS_UPLOAD,
        PermissionCode.SERVICES_VIEW,
        PermissionCode.SERVICES_CREATE,
        PermissionCode.SERVICES_EDIT,
        PermissionCode.SERVICES_CLOSE,
        PermissionCode.REPORTS_VIEW,
        PermissionCode.WORKFLOW_SALES_VIEW,
        PermissionCode.WORKFLOW_SALES_TRANSITION_DELIVERY,
    ],
}

ROLE_PERMISSIONS[RoleCode.DIRETOR] = list(ROLE_PERMISSIONS[RoleCode.GERENTE])
