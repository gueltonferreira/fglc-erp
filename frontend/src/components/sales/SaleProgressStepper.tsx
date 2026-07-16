import { compactSteps, getSaleStepIndex, stepTone, stepToneClass } from '@/lib/sale-utils'

interface SaleProgressStepperProps {
  currentState: string
  paymentPath?: import('@/lib/workflow-path').SalePaymentPath
}

export function SaleProgressStepper({ currentState, paymentPath = 'partial' }: SaleProgressStepperProps) {
  const cancelled = currentState === 'cancelled'
  const currentIndex = getSaleStepIndex(currentState, paymentPath)
  const steps = compactSteps(paymentPath)

  return (
    <div className="overflow-x-auto pb-2">
      <div className="flex min-w-max items-center gap-2">
        {steps.map((step, index) => {
          const tone = stepTone(index, currentIndex, cancelled)
          return (
            <div key={step.state} className="flex items-center gap-2">
              <div className="flex flex-col items-center gap-1">
                <div
                  className={`flex h-7 w-7 items-center justify-center rounded-full text-xs font-medium ${stepToneClass[tone]}`}
                  title={step.label}
                >
                  {index + 1}
                </div>
                <span className="max-w-[4.5rem] text-center text-[10px] leading-tight text-muted-foreground">
                  {step.label}
                </span>
              </div>
              {index < steps.length - 1 && (
                <div className="mb-4 h-px w-6 bg-border last:hidden" />
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
