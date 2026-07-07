"""Testes de regras do serviço de leads (Release 0.1)."""

from app.modules.crm.constants import LeadStatus


def test_converted_lead_status_constant():
    assert LeadStatus.CONVERTED == 'converted'


def test_lead_pipeline_includes_new_status():
    from app.modules.crm.constants import LEAD_PIPELINE_ORDER

    assert 'new' in LEAD_PIPELINE_ORDER
