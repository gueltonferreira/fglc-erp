"""Testes de contrato do módulo sales — schemas e serialização."""

from app.modules.sales.schemas.finance_inputs import ContractCreate, PaymentRegister
from app.modules.sales.schemas.sale import SaleDetailResponse
from app.modules.workflow.schemas.workflow import WorkflowInstanceResponse, WorkflowTransitionResponse


def test_finance_inputs_importable_from_sale_module():
    from app.modules.sales.schemas import sale as sale_module

    assert sale_module.ContractCreate is ContractCreate
    assert sale_module.PaymentRegister is PaymentRegister


def test_sale_detail_response_requires_typed_workflow():
    workflow = WorkflowInstanceResponse(
        id='00000000-0000-4000-8000-000000000001',
        reference_number='WF-2026-0001',
        workflow_type='sale_lot',
        workflow_name='Venda de Lote',
        current_state='lead',
        current_state_label='Lead',
        subject_type='lead',
        subject_id='00000000-0000-4000-8000-000000000002',
        version=1,
        created_at='2026-07-09T10:00:00Z',
        updated_at='2026-07-09T10:00:00Z',
        transitions=[
            WorkflowTransitionResponse(
                id='00000000-0000-4000-8000-000000000003',
                from_state='lead',
                to_state='visit_scheduled',
                user_id=None,
                transitioned_at='2026-07-09T10:01:00Z',
            )
        ],
    )
    detail = SaleDetailResponse(workflow=workflow)
    dumped = detail.model_dump(mode='json')
    assert isinstance(dumped['workflow']['transitions'], list)
    assert dumped['workflow']['transitions'][0]['to_state'] == 'visit_scheduled'


def test_contract_create_validation():
    payload = ContractCreate(
        sale_modality='installment',
        down_payment=1000,
        installment_count=2,
    )
    assert payload.sale_modality == 'installment'


def test_payment_register_validation():
    payload = PaymentRegister(amount_paid=500, payment_method='numerario')
    assert payload.amount_paid == 500
