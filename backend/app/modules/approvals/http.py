"""Helpers HTTP para respostas do Approval Gateway."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from fastapi.responses import JSONResponse

from app.modules.approvals.constants import GatewayStatus
from app.modules.approvals.services.gateway import ApprovalGatewayResult


def gateway_pending_response(result: ApprovalGatewayResult) -> JSONResponse:
    """HTTP 202 quando a operação fica pendente de aprovação."""
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={
            'approval_status': GatewayStatus.PENDING,
            'request_id': str(result.request_id) if result.request_id else None,
            'reference_number': result.reference_number,
            'approval_token': result.approval_token,
            'entity': result.entity,
            'action': result.action,
            'lock_version': result.lock_version,
            'message': result.message,
        },
    )


def raise_if_gateway_denied(result: ApprovalGatewayResult) -> None:
    if result.status == GatewayStatus.DENIED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=result.message or 'Operação negada pelo motor de aprovações',
        )


def is_auto_executed(result: ApprovalGatewayResult) -> bool:
    return result.status == GatewayStatus.AUTO_EXECUTED


def is_pending(result: ApprovalGatewayResult) -> bool:
    return result.status == GatewayStatus.PENDING


def approval_meta(result: ApprovalGatewayResult) -> dict[str, Any]:
    return {
        'approval_status': result.status,
        'request_id': str(result.request_id) if result.request_id else None,
        'reference_number': result.reference_number,
        'approval_token': result.approval_token,
        'entity': result.entity,
        'action': result.action,
        'lock_version': result.lock_version,
        'message': result.message,
    }
