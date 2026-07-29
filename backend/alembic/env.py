import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config import settings
from app.core.database import Base
from app.models import (  # noqa: F401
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
    AuditLog,
    CashSession,
    CommercialAgendaEvent,
    CommercialContact,
    CommercialFollowUp,
    CommercialReminder,
    CompanySettings,
    FinancialEvent,
    Lead,
    Client,
    Contract,
    Development,
    DevelopmentMap,
    Document,
    Lot,
    Payment,
    PaymentAllocation,
    PaymentPlanTemplate,
    Permission,
    PostSaleCharge,
    PostSaleReceipt,
    PostSaleService,
    Receipt,
    Receivable,
    Reservation,
    Role,
    RolePermission,
    SaleDocumentationAttachment,
    SaleDocumentationEvent,
    SaleDocumentationItem,
    User,
    UserPermission,
    WorkflowInstance,
    WorkflowTransition,
    WorkflowTransitionDocument,
    WorkflowEventLog,
    DevelopmentFinancialObligation,
    DevelopmentObligationLotEvent,
    DevelopmentObligationPayment,
    DevelopmentObligationPaymentAttachment,
    SettlementObligation,
    SettlementPayment,
    SettlementPaymentAttachment,
)

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url)

# CRITICAL: disable_existing_loggers must stay False.
# Default fileConfig(..., disable_existing_loggers=True) permanently disables
# uvicorn's loggers when migrations run from FastAPI lifespan (ensure_database_ready),
# so "Application startup complete" / "Uvicorn running" never appear and the process
# looks hung/crashed even though the server may already be listening.
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    # Reutilizar ligação injectada por ensure_database_ready() via config.attributes.
    # Evita asyncio.run() dentro do event loop do Uvicorn (deadlock no arranque).
    connection = config.attributes.get('connection')
    if connection is not None:
        do_run_migrations(connection)
        return

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(run_async_migrations())
    else:
        raise RuntimeError(
            'Alembic não pode iniciar um event loop aninhado. '
            'Use ensure_database_ready() no arranque ou o CLI `alembic upgrade head`.'
        )


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
