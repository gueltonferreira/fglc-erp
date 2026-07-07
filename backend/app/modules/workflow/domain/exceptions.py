class WorkflowError(Exception):
    """Erro base do motor de workflow."""


class WorkflowNotFoundError(WorkflowError):
    pass


class InvalidTransitionError(WorkflowError):
    def __init__(self, from_state: str, to_state: str, message: str | None = None):
        self.from_state = from_state
        self.to_state = to_state
        detail = message or f'Transição inválida: {from_state} → {to_state}'
        super().__init__(detail)


class WorkflowTerminalError(WorkflowError):
    pass


class WorkflowRuleViolationError(WorkflowError):
    pass


class WorkflowConflictError(WorkflowError):
    pass
