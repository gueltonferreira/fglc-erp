import { api } from '@/services/api'
import type {
  Contract,
  ContractCreatePayload,
  ContractSummary,
  Payment,
  PaymentRegisterPayload,
  PaymentRegisterResponse,
  SaleDetail,
  SaleListResponse,
} from '@/types/sales'

export const salesService = {
  list: (params?: { skip?: number; limit?: number; state?: string; search?: string }) =>
    api.get<SaleListResponse>('/sales', { params }).then((r) => r.data),

  get: (workflowId: string) => api.get<SaleDetail>(`/sales/${workflowId}`).then((r) => r.data),

  createContract: (workflowId: string, data: ContractCreatePayload) =>
    api.post<Contract>(`/sales/${workflowId}/contract`, data).then((r) => r.data),

  getContract: (workflowId: string) =>
    api.get<Contract>(`/sales/${workflowId}/contract`).then((r) => r.data),

  listPayments: (contractId: string) =>
    api.get<Payment[]>(`/sales/contracts/${contractId}/payments`).then((r) => r.data),

  getSummary: (contractId: string) =>
    api.get<ContractSummary>(`/sales/contracts/${contractId}/summary`).then((r) => r.data),

  registerPayment: (contractId: string, paymentId: string, data: PaymentRegisterPayload) =>
    api
      .post<PaymentRegisterResponse>(`/sales/contracts/${contractId}/payments/${paymentId}/pay`, data)
      .then((r) => r.data),
}
