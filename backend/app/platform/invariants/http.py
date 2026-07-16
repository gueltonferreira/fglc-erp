"""HTTP mapping for BusinessInvariantError."""

from __future__ import annotations

from fastapi import HTTPException, status

from app.platform.invariants.exceptions import BusinessInvariantError


def invariant_http_error(exc: BusinessInvariantError) -> HTTPException:
    code = (
        status.HTTP_409_CONFLICT
        if exc.conflict
        else status.HTTP_422_UNPROCESSABLE_ENTITY
    )
    return HTTPException(
        status_code=code,
        detail={
            'message': exc.message,
            'code': exc.code,
            'invariant': True,
            'context': exc.context,
        },
    )


def raise_invariant_http(exc: BusinessInvariantError) -> None:
    raise invariant_http_error(exc) from exc
