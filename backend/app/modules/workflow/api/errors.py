from fastapi import HTTPException, status

from app.modules.workflow.domain.exceptions import (
    InvalidTransitionError,
    WorkflowConflictError,
    WorkflowError,
    WorkflowNotFoundError,
    WorkflowRuleViolationError,
    WorkflowTerminalError,
)
from app.platform.invariants.exceptions import BusinessInvariantError
from app.platform.invariants.http import invariant_http_error


def workflow_http_error(exc: WorkflowError | BusinessInvariantError) -> HTTPException:
    if isinstance(exc, BusinessInvariantError):
        return invariant_http_error(exc)
    if isinstance(exc, WorkflowNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, WorkflowConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, (InvalidTransitionError, WorkflowRuleViolationError, WorkflowTerminalError)):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
