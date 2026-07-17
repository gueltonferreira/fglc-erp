"""Tests for the permanent startup validation suite."""

from __future__ import annotations

import logging

import pytest
from fastapi import FastAPI

from app.core.startup_validation import (
    CheckResult,
    ValidationReport,
    check_configuration,
    check_dependency_graph,
    check_environment_variables,
    check_lifespan_wiring,
    check_router_registration,
    check_startup_events,
    emit_diagnostic,
    format_diagnostic,
    run_startup_validation_suite,
)
from app.main import app
from app.modules.approvals.services.handlers import register_approval_handlers


def test_configuration_check_passes():
    result = check_configuration()
    assert result.ok, result.detail
    assert result.module == 'app.core.config'


def test_environment_variables_check_passes():
    result = check_environment_variables()
    assert result.ok, result.detail


def test_dependency_graph_imports_critical_modules():
    result = check_dependency_graph()
    assert result.ok, result.detail


def test_router_registration_includes_required_routes():
    result = check_router_registration(app)
    assert result.ok, result.detail


def test_lifespan_wiring_present():
    result = check_lifespan_wiring(app)
    assert result.ok, result.detail


def test_startup_events_require_handlers_and_uvicorn_loggers():
    register_approval_handlers()
    for name in ('uvicorn', 'uvicorn.error', 'uvicorn.access'):
        logging.getLogger(name).disabled = False
    result = check_startup_events()
    assert result.ok, result.detail


def test_startup_events_detect_silenced_uvicorn_loggers():
    register_approval_handlers()
    logging.getLogger('uvicorn.error').disabled = True
    try:
        result = check_startup_events()
        assert not result.ok
        assert 'uvicorn' in result.detail.lower() or 'fileConfig' in result.detail
        assert result.module == 'alembic.env.fileConfig'
    finally:
        logging.getLogger('uvicorn.error').disabled = False


def test_diagnostic_identifies_failing_module():
    report = ValidationReport(
        results=[
            CheckResult('configuration', 'app.core.config', True, 'ok'),
            CheckResult(
                'router_registration',
                'app.api.v1.router / app.main',
                False,
                'Missing routes: GET /api/v1/ghost',
            ),
        ]
    )
    text = format_diagnostic(report)
    assert 'STARTUP VALIDATION FAILED' in text
    assert 'Zentra Platform' in text or 'STARTUP VALIDATION FAILED' in text
    assert 'app.api.v1.router / app.main' in text
    assert 'FIRST FAILURE' in text
    assert 'router_registration' in text


def test_emit_diagnostic_writes_stderr(capsys):
    report = ValidationReport(
        results=[CheckResult('configuration', 'app.core.config', False, 'broken')]
    )
    emit_diagnostic(report)
    captured = capsys.readouterr()
    assert 'STARTUP VALIDATION FAILED' in captured.err
    assert 'app.core.config' in captured.err


def test_router_check_fails_for_empty_app():
    empty = FastAPI()
    result = check_router_registration(empty)
    assert not result.ok
    assert 'Missing routes' in result.detail


@pytest.mark.asyncio
async def test_full_suite_passes_on_live_app():
    register_approval_handlers()
    for name in ('uvicorn', 'uvicorn.error', 'uvicorn.access'):
        logging.getLogger(name).disabled = False
    report = await run_startup_validation_suite(app)
    assert report.ok
    assert len(report.results) == 10


def test_health_after_startup_validation(client):
    response = client.get('/health')
    assert response.status_code == 200
    assert response.json()['status'] == 'healthy'


def test_docs_after_startup_validation(client):
    response = client.get('/docs')
    assert response.status_code == 200
