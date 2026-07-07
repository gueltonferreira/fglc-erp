import type { LucideIcon } from 'lucide-react'
import {
  Bookmark,
  CheckCircle2,
  CreditCard,
  FileText,
  LandPlot,
  Target,
  Users,
} from 'lucide-react'

export type DemoFlowStepId =
  | 'lead'
  | 'client'
  | 'deal'
  | 'reservation'
  | 'contract'
  | 'payment'
  | 'settlement'
  | 'lot'

export interface DemoFlowStep {
  id: DemoFlowStepId
  label: string
  icon: LucideIcon
}

export const DEMO_FLOW_STEPS: DemoFlowStep[] = [
  { id: 'lead', label: 'Lead', icon: Target },
  { id: 'client', label: 'Cliente', icon: Users },
  { id: 'deal', label: 'Negócio', icon: Bookmark },
  { id: 'reservation', label: 'Reserva', icon: LandPlot },
  { id: 'contract', label: 'Contrato', icon: FileText },
  { id: 'payment', label: 'Pagamento', icon: CreditCard },
  { id: 'settlement', label: 'Quitação', icon: CheckCircle2 },
  { id: 'lot', label: 'Lote', icon: LandPlot },
]

export const DEMO_SCENARIO_HINTS: Record<string, string> = {
  'WF-2026-0001': 'Venda à vista — fluxo completo até quitação do lote',
  'WF-2026-0002': 'Financiamento a 24 prestações — contrato activo, em pagamento',
  'WF-2026-0003': 'Reserva formalizada — aguarda pagamento de entrada',
}
