import { ChevronDown } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { DemoFlowStep, DemoFlowStepId } from '@/types/demo'

interface DemoFlowNavProps {
  steps: DemoFlowStep[]
  activeStep: DemoFlowStepId
  onStepChange: (step: DemoFlowStepId) => void
  stepAvailable: (step: DemoFlowStepId) => boolean
}

export function DemoFlowNav({
  steps,
  activeStep,
  onStepChange,
  stepAvailable,
}: DemoFlowNavProps) {
  return (
    <nav aria-label="Fluxo de demonstração" className="flex flex-col items-stretch gap-0">
      {steps.map((step, index) => {
        const Icon = step.icon
        const isActive = step.id === activeStep
        const hasData = stepAvailable(step.id)

        return (
          <div key={step.id} className="flex flex-col items-center">
            <button
              type="button"
              onClick={() => onStepChange(step.id)}
              className={cn(
                'flex w-full max-w-xs items-center gap-3 rounded-lg border px-4 py-3 text-left transition-colors',
                isActive
                  ? 'border-primary bg-primary/10 text-foreground shadow-sm'
                  : 'border-border bg-card text-muted-foreground hover:border-primary/40 hover:bg-muted/50',
                !hasData && !isActive && 'opacity-70',
              )}
            >
              <span
                className={cn(
                  'flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-semibold',
                  isActive ? 'bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground',
                )}
              >
                <Icon className="h-4 w-4" />
              </span>
              <span className="flex flex-col gap-0.5">
                <span className="text-sm font-medium text-foreground">{step.label}</span>
                <span className="text-xs text-muted-foreground">
                  {hasData ? 'Dados disponíveis' : 'Sem dados neste cenário'}
                </span>
              </span>
            </button>
            {index < steps.length - 1 && (
              <ChevronDown className="my-1 h-5 w-5 text-muted-foreground/60" aria-hidden />
            )}
          </div>
        )
      })}
    </nav>
  )
}
