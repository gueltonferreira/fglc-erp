"""Motor único de workflow comercial — todas as transições passam por aqui."""
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.core.permissions import PermissionCode
from app.models.workflow import WorkflowInstance
from app.modules.reservations.services.reservation_service import ReservationService
from app.modules.sales.schemas.sale import ContractCreate, PaymentRegister
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.sales.services.payment_service import PaymentService
from app.modules.workflow.definitions.registry import WorkflowDefinitionRegistry
from app.modules.workflow.definitions.sale_lot_states import (
    ADVANCE_ACTION_LABELS,
    SALE_LOT_COMMERCIAL_STATES,
    SALE_LOT_DELIVERY_STATES,
    SALE_LOT_FINANCIAL_STATES,
    SALE_LOT_LEGAL_STATES,
    SALE_LOT_TERMINAL_STATES,
    SaleLotState,
    next_state,
)
from app.modules.workflow.domain.sale_lot_paths import (
    PAYMENT_PATH_FULL_CASH,
    PAYMENT_PATH_PARTIAL,
    RESERVATION_ACTION_LABELS,
    is_full_cash_path,
    next_state_for_path,
    persist_payment_path,
    resolve_payment_path,
)
from app.modules.workflow.domain.exceptions import WorkflowNotFoundError, WorkflowRuleViolationError, WorkflowConflictError
from app.modules.workflow.infrastructure.persistence import SqlAlchemyWorkflowRepository
from app.modules.workflow.schemas.workflow import (
    WorkflowAdvanceRequest,
    WorkflowAdvanceResult,
    WorkflowCommandResponse,
)
from app.modules.documentation.services.documentation_service import SaleDocumentationService
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService

_repository = SqlAlchemyWorkflowRepository()


class SaleWorkflowEngine:
  """Orquestra validações, operações de domínio e transições do fluxo de venda."""

  @staticmethod
  def required_permission_for_state(state: str) -> PermissionCode:
      if state in SALE_LOT_FINANCIAL_STATES:
          return PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL
      if state in SALE_LOT_LEGAL_STATES:
          return PermissionCode.WORKFLOW_SALES_TRANSITION_LEGAL
      if state in SALE_LOT_DELIVERY_STATES:
          return PermissionCode.WORKFLOW_SALES_TRANSITION_DELIVERY
      return PermissionCode.WORKFLOW_SALES_TRANSITION

  @staticmethod
  def _required_permission_for_advance(
      state: str,
      *,
      payload: WorkflowAdvanceRequest | None = None,
      payload_kind: str | None = None,
  ) -> PermissionCode:
      """Operações financeiras exigem permissão financeira mesmo em fases comerciais."""
      if payload is not None and payload.payment is not None:
          return PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL
      if payload_kind in {'contract_payment', 'payment', 'finance_confirm'}:
          return PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL
      # Contract-only handoff is a commercial action (creates Finance Task for Caixa).
      if payload_kind in {'contract_handoff', 'finance_handoff'}:
          return PermissionCode.WORKFLOW_SALES_TRANSITION
      return SaleWorkflowEngine.required_permission_for_state(state)

  @staticmethod
  def _payload_kind(state: str) -> str | None:
      if state == SaleLotState.QUALIFIED:
          return 'lot'
      if state == SaleLotState.RESERVATION:
          return 'finance_handoff'
      if state in {SaleLotState.ENTRADA_RECEBIDA, SaleLotState.IN_PAYMENT}:
          return 'payment'
      return None

  @staticmethod
  async def get_command(
      db: AsyncSession,
      instance_id: UUID,
      *,
      user_permissions: set[str],
  ) -> WorkflowCommandResponse:
      from app.modules.finance_tasks.services import FinanceTaskService

      instance = await _repository.get_by_id(db, instance_id)
      if not instance:
          raise WorkflowNotFoundError('Negócio não encontrado')

      current = instance.current_state
      definition = WorkflowDefinitionRegistry.get(instance.workflow_type)
      contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
      payment_path = resolve_payment_path(instance, contract)
      pending_task = None
      finance_task_payload = None
      if current == SaleLotState.RESERVATION:
          pending_task = await FinanceTaskService.get_pending_for_workflow(db, instance.id)
          if pending_task:
              finance_task_payload = (
                  await FinanceTaskService.to_response(db, pending_task)
              ).model_dump(mode='json')

      if current in SALE_LOT_TERMINAL_STATES:
          return WorkflowCommandResponse(
              workflow_id=instance.id,
              current_state=current,
              current_state_label=definition.label_for(current),
              action_label='Concluído' if current == SaleLotState.COMPLETED else 'Cancelado',
              can_advance=False,
              requires_payload=None,
              blockers=[],
              next_state=None,
          )

      nxt = next_state_for_path(current, payment_path)
      if current == SaleLotState.RESERVATION:
          if pending_task:
              payload_kind = 'finance_handoff'
          elif not contract:
              payload_kind = 'contract_handoff'
          else:
              payload_kind = 'finance_handoff'
          # Ready only after Caixa confirms payment (down payment / full cash).
          ready = False
          if contract:
              if is_full_cash_path(payment_path):
                  ready = SaleFinanceHelper.is_fully_paid(contract)
              else:
                  ready = SaleFinanceHelper.is_down_payment_paid(contract)
          if ready and not pending_task:
              payload_kind = None
      else:
          payload_kind = SaleWorkflowEngine._payload_kind(current)

      permission = SaleWorkflowEngine._required_permission_for_advance(
          current, payload_kind=payload_kind
      )
      blockers = await SaleWorkflowEngine._collect_blockers(db, instance, payment_path=payment_path)
      if current == SaleLotState.RESERVATION and pending_task:
          blockers = [
              *blockers,
              f'Aguardando Caixa — tarefa {pending_task.task_code}',
          ]

      can_advance = (
          nxt is not None
          and permission.value in user_permissions
          and not blockers
          and payload_kind is None
      )

      action_label = ADVANCE_ACTION_LABELS.get(current, 'Avançar')
      if current == SaleLotState.RESERVATION:
          if pending_task:
              action_label = 'Aguardando confirmação do Caixa'
          elif not contract:
              action_label = 'Definir contrato e gerar código Caixa'
          else:
              action_label = 'Gerar código para o Caixa'
          if can_advance:
              if contract and contract.sale_modality == 'cash':
                  action_label = RESERVATION_ACTION_LABELS[PAYMENT_PATH_FULL_CASH]
              else:
                  action_label = 'Avançar'

      return WorkflowCommandResponse(
          workflow_id=instance.id,
          current_state=current,
          current_state_label=definition.label_for(current),
          action_label=action_label,
          can_advance=can_advance,
          requires_payload=payload_kind,
          blockers=blockers,
          next_state=nxt,
          required_permission=permission.value,
          finance_task=finance_task_payload,
      )

  @staticmethod
  async def _collect_blockers(
      db: AsyncSession,
      instance: WorkflowInstance,
      *,
      payment_path: str | None = None,
  ) -> list[str]:
      blockers: list[str] = []
      current = instance.current_state
      contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
      path = payment_path or resolve_payment_path(instance, contract)

      if current == SaleLotState.QUALIFIED and not instance.lot_id:
          blockers.append('Associe um lote antes de reservar')

      if current == SaleLotState.RESERVATION:
          if not instance.lot_id:
              blockers.append('Lote não associado')
          if not instance.client_id:
              blockers.append('Cliente não associado')

      if current == SaleLotState.PAYMENT_PLAN and contract and not is_full_cash_path(path):
          if (
              contract.sale_modality == 'installment'
              and not ContractService.has_installment_schedule(contract)
          ):
              blockers.append('Gere o plano de pagamentos antes de iniciar prestações')

      if current == SaleLotState.IN_PAYMENT and contract:
          if not SaleFinanceHelper.is_fully_paid(contract) and not contract.payments:
              blockers.append('Plano de pagamentos não encontrado')

      if current == SaleLotState.PAID_OFF and contract and not SaleFinanceHelper.is_fully_paid(contract):
          blockers.append('Contrato ainda não está integralmente quitado')

      if current == SaleLotState.DOCUMENTATION:
          doc_count = await SaleDocumentationService.count_registered_for_workflow(db, instance.id)
          if doc_count < 1:
              blockers.append('Registe pelo menos um documento antes de concluir a venda')

      return blockers

  @staticmethod
  async def advance(
      db: AsyncSession,
      instance_id: UUID,
      payload: WorkflowAdvanceRequest,
      *,
      user_id: UUID | None,
      user_permissions: set[str],
  ) -> WorkflowAdvanceResult:
      instance = await _repository.get_by_id_for_update(db, instance_id)
      if not instance:
          raise WorkflowNotFoundError('Negócio não encontrado')

      if not payload.expected_state:
          raise WorkflowRuleViolationError(
              'Estado actual do negócio em falta. Actualize a página e tente novamente.'
          )
      if instance.current_state != payload.expected_state:
          raise WorkflowConflictError(
              'O negócio foi actualizado noutra sessão. Actualize a página e tente novamente.'
          )

      current = instance.current_state
      if current in SALE_LOT_TERMINAL_STATES:
          raise WorkflowRuleViolationError('Negócio em estado terminal')

      permission = SaleWorkflowEngine._required_permission_for_advance(current, payload=payload)
      if permission.value not in user_permissions:
          raise WorkflowRuleViolationError('Sem permissão para esta operação')

      # Entrada at Reserva must go through Finance Task confirm (Caixa), not Sales payment form.
      if (
          current == SaleLotState.RESERVATION
          and payload.payment is not None
          and PermissionCode.FINANCE_TASKS_CONFIRM.value not in user_permissions
      ):
          raise WorkflowRuleViolationError(
              'O pagamento da entrada deve ser confirmado pelo Caixa via tarefa financeira'
          )

      operations: list[str] = []
      if current == SaleLotState.QUALIFIED and payload.lot_id and not instance.lot_id:
          await SaleWorkflowService.link_entities(db, instance.id, lot_id=payload.lot_id)
          operations.append('lot_linked')
          await db.refresh(instance, attribute_names=['lot_id', 'development_id'])

      blockers = await SaleWorkflowEngine._collect_blockers(db, instance)
      if blockers and current not in {SaleLotState.IN_PAYMENT, SaleLotState.ENTRADA_RECEBIDA}:
          raise WorkflowRuleViolationError(blockers[0])

      await SaleWorkflowEngine._prepare_advance(db, instance, payload, user_id=user_id, operations=operations)

      contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
      payment_path = resolve_payment_path(instance, contract)
      nxt = next_state_for_path(current, payment_path)
      if not nxt:
          raise WorkflowRuleViolationError('Não há próximo estado')

      if current == SaleLotState.IN_PAYMENT:
          contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
          if contract and not SaleFinanceHelper.is_fully_paid(contract):
              if payload.payment:
                  operations.append('payment_registered')
              else:
                  raise WorkflowRuleViolationError('Registe o pagamento pendente antes de avançar')
          if contract and not SaleFinanceHelper.is_fully_paid(contract):
              workflow = await SaleWorkflowService.get_by_id(db, instance_id)
              return WorkflowAdvanceResult(
                  workflow=workflow,
                  operations=operations,
                  advanced=False,
                  message='Pagamento registado. Continue até quitar todas as prestações.',
              )

      workflow = await SaleWorkflowService.transition(
          db,
          instance_id,
          to_state=nxt,
          user_id=user_id,
          observations=payload.observations,
          document_ids=payload.document_ids,
          metadata=payload.metadata,
      )

      await AuditService.log(
          db,
          user_id=user_id,
          action='workflow.sale.advance',
          entity_name='workflow_instance',
          entity_id=instance_id,
          new_values={
              'from_state': current,
              'to_state': nxt,
              'operations': operations,
          },
      )

      return WorkflowAdvanceResult(
          workflow=workflow,
          operations=operations,
          advanced=True,
          message=f'Negócio avançado para {workflow.current_state_label}',
      )

  @staticmethod
  async def _prepare_advance(
      db: AsyncSession,
      instance: WorkflowInstance,
      payload: WorkflowAdvanceRequest,
      *,
      user_id: UUID | None,
      operations: list[str],
  ) -> None:
      current = instance.current_state

      if current == SaleLotState.QUALIFIED and payload.lot_id:
          if instance.lot_id != payload.lot_id:
              await SaleWorkflowService.link_entities(db, instance.id, lot_id=payload.lot_id)
              operations.append('lot_linked')

      if current == SaleLotState.RESERVATION:
          await ReservationService.ensure_for_workflow(db, instance, seller_id=user_id)
          operations.append('reservation_ensured')
          contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
          if not contract:
              if not payload.contract:
                  raise WorkflowRuleViolationError('Defina as condições do contrato para receber entrada')
              contract = await ContractService.create_for_workflow(
                  db,
                  instance,
                  ContractCreate(**payload.contract.model_dump()),
                  seller_id=user_id,
              )
              operations.append('contract_created')

          payment_path = (
              PAYMENT_PATH_FULL_CASH
              if contract.sale_modality == 'cash'
              else PAYMENT_PATH_PARTIAL
          )
          persist_payment_path(instance, payment_path)
          await db.flush()

          if is_full_cash_path(payment_path):
              if payload.payment:
                  payment = SaleWorkflowEngine._next_pending_payment(contract)
                  if payment:
                      await PaymentService.register_payment(
                          db,
                          contract.id,
                          payment.id,
                          PaymentRegister(**payload.payment.model_dump()),
                          user_id=user_id,
                      )
                      operations.extend(['payment_registered', 'receipt_issued', 'full_payment_settled'])
                  elif not SaleFinanceHelper.is_fully_paid(contract):
                      raise WorkflowRuleViolationError('Registe o pagamento integral')
              elif not SaleFinanceHelper.is_fully_paid(contract):
                  raise WorkflowRuleViolationError('Registe o pagamento integral')
              await AuditService.log(
                  db,
                  user_id=user_id,
                  action='workflow.sale.full_payment',
                  entity_name='workflow_instance',
                  entity_id=instance.id,
                  new_values={
                      'contract_id': str(contract.id),
                      'total_amount': str(contract.total_amount),
                      'payment_path': payment_path,
                  },
              )
          else:
              if payload.payment:
                  payment = SaleWorkflowEngine._next_pending_payment(contract)
                  if payment and payment.installment_number is not None:
                      raise WorkflowRuleViolationError(
                          'Na fase de Reserva só pode registar o pagamento da entrada'
                      )
                  if payment:
                      await PaymentService.register_payment(
                          db,
                          contract.id,
                          payment.id,
                          PaymentRegister(**payload.payment.model_dump()),
                          user_id=user_id,
                      )
                      operations.extend(['payment_registered', 'receipt_issued'])
                  elif SaleFinanceHelper.is_down_payment_paid(contract):
                      pass
                  else:
                      raise WorkflowRuleViolationError('Registe o pagamento da entrada')
              elif not SaleFinanceHelper.is_down_payment_paid(contract):
                  raise WorkflowRuleViolationError('Registe o pagamento da entrada')

      if current == SaleLotState.CONTRACT_SIGNED:
          contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
          if not contract:
              raise WorkflowRuleViolationError('Contrato não encontrado')
          payment_path = resolve_payment_path(instance, contract)
          if not is_full_cash_path(payment_path):
              created = await ContractService.ensure_payment_plan(db, contract)
              if created:
                  operations.append('payment_plan_generated')

      if current == SaleLotState.IN_PAYMENT and payload.payment:
          contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
          if not contract:
              raise WorkflowRuleViolationError('Contrato não encontrado')
          payment = SaleWorkflowEngine._next_pending_payment(contract)
          if not payment:
              raise WorkflowRuleViolationError('Não há prestações pendentes')
          await PaymentService.register_payment(
              db,
              contract.id,
              payment.id,
              PaymentRegister(**payload.payment.model_dump()),
              user_id=user_id,
          )
          operations.extend(['payment_registered', 'receipt_issued'])

  @staticmethod
  def _next_pending_payment(contract):
      from app.modules.finance.services.calculator import FinanceCalculator

      open_payments = FinanceCalculator.open_payments(contract)
      return open_payments[0] if open_payments else None
