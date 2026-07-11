from app.modules.workflow.definitions.sale_lot_states import (
    SALE_LOT_LABELS,
    SALE_LOT_MAIN_PATH,
    SALE_LOT_TERMINAL_STATES,
    SaleLotState,
)
from app.modules.workflow.domain.sale_lot_paths import branch_allowed_targets
from app.modules.workflow.domain.hooks import WorkflowHooks
from app.modules.workflow.domain.state_machine import StateDefinition, WorkflowDefinition


def _build_sale_lot_transitions() -> dict[str, frozenset[str]]:
    transitions: dict[str, frozenset[str]] = {}
    for index, state in enumerate(SALE_LOT_MAIN_PATH):
        allowed: set[str] = set(branch_allowed_targets(state))
        if index + 1 < len(SALE_LOT_MAIN_PATH):
            allowed.add(SALE_LOT_MAIN_PATH[index + 1])
        if state not in SALE_LOT_TERMINAL_STATES:
            allowed.add(SaleLotState.CANCELLED)
        transitions[state] = frozenset(allowed)
    transitions[SaleLotState.CANCELLED] = frozenset()
    return transitions


SALE_LOT_DEFINITION = WorkflowDefinition(
    code='sale_lot',
    name='Venda de Lote',
    version=1,
    initial_state=SaleLotState.LEAD,
    states={
        code: StateDefinition(
            code=code,
            label=SALE_LOT_LABELS[code],
            is_terminal=code in SALE_LOT_TERMINAL_STATES,
        )
        for code in SALE_LOT_LABELS
    },
    transitions=_build_sale_lot_transitions(),
    reference_prefix='WF',
    cancellable_states=frozenset(s for s in SALE_LOT_MAIN_PATH if s not in SALE_LOT_TERMINAL_STATES),
)

_sale_lot_hooks: WorkflowHooks | None = None


def get_sale_lot_hooks() -> WorkflowHooks:
    global _sale_lot_hooks
    if _sale_lot_hooks is None:
        from app.modules.workflow.integrations.sale_lot import (
            SaleLotCancelGuard,
            SaleLotClientGuard,
            SaleLotContractGuard,
            SaleLotContractLifecycleEffect,
            SaleLotContractSignedGuard,
            SaleLotDownPaymentGuard,
            SaleLotLeadSyncEffect,
            SaleLotLotAvailabilityGuard,
            SaleLotLotSyncEffect,
            SaleLotPaidOffGuard,
            SaleLotRequireLotGuard,
            SaleLotReservationSyncEffect,
            SaleLotTerminalTimestampsEffect,
        )

        from app.modules.workflow.integrations.sale_lot_path_guard import SaleLotPathGuard

        _sale_lot_hooks = WorkflowHooks(
            guards=[
                SaleLotCancelGuard(),
                SaleLotRequireLotGuard(),
                SaleLotClientGuard(),
                SaleLotLotAvailabilityGuard(),
                SaleLotPathGuard(),
                SaleLotContractGuard(),
                SaleLotDownPaymentGuard(),
                SaleLotContractSignedGuard(),
                SaleLotPaidOffGuard(),
            ],
            effects=[
                SaleLotTerminalTimestampsEffect(),
                SaleLotContractLifecycleEffect(),
                SaleLotLotSyncEffect(),
                SaleLotReservationSyncEffect(),
                SaleLotLeadSyncEffect(),
            ],
        )
    return _sale_lot_hooks


WORKFLOW_TYPE_SALE = SALE_LOT_DEFINITION.code
WORKFLOW_TYPE_SALE_LEGACY = 'sale'
