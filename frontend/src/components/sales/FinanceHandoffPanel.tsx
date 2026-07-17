import { Copy, Landmark } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { usePermission } from '@/hooks/usePermission'
import { formatMoney } from '@/lib/sale-utils'
import { notify } from '@/lib/notify'
import { formatDateTime } from '@/lib/locale'
import type { FinanceTaskSummary } from '@/types/workflow'
import { PERMISSIONS } from '@/types/auth'

interface FinanceHandoffPanelProps {
  task: FinanceTaskSummary
}

export function FinanceHandoffPanel({ task }: FinanceHandoffPanelProps) {
  const { hasPermission } = usePermission()
  const canConfirm = hasPermission(PERMISSIONS.FINANCE_TASKS_CONFIRM)
  const copyCode = async () => {
    try {
      await navigator.clipboard.writeText(task.task_code)
      notify.success('Código copiado')
    } catch {
      notify.error('Não foi possível copiar o código')
    }
  }

  return (
    <Card className="border-amber-200 bg-amber-50/60 dark:border-amber-900 dark:bg-amber-950/30">
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 text-base">
          <Landmark className="h-4 w-4" />
          Aguardando confirmação do Caixa
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-muted-foreground">Código da tarefa financeira</span>
          <code className="rounded bg-background px-2 py-1 font-mono text-base font-semibold tracking-wide">
            {task.task_code}
          </code>
          <Button type="button" size="sm" variant="outline" onClick={() => void copyCode()}>
            <Copy className="mr-1 h-3.5 w-3.5" />
            Copiar
          </Button>
        </div>
        <div className="grid gap-2 sm:grid-cols-3">
          <div>
            <p className="text-xs text-muted-foreground">Departamento responsável</p>
            <p className="font-medium capitalize">{task.responsible_department}</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Estado</p>
            <Badge variant="warning">{task.status}</Badge>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Valor esperado</p>
            <p className="font-medium">{formatMoney(Number(task.expected_amount))}</p>
          </div>
        </div>
        <p className="text-muted-foreground">
          {canConfirm ? (
            <>
              Confirme a entrada na fila do Caixa ou entregue o código{' '}
              <strong>{task.task_code}</strong> a outro utilizador. Criado em{' '}
              {formatDateTime(task.created_at)}.
            </>
          ) : (
            <>
              Entregue o código <strong>{task.task_code}</strong> ao Caixa. Criado em{' '}
              {formatDateTime(task.created_at)}.
            </>
          )}
        </p>
        {canConfirm && task.status === 'pending' ? (
          <Button asChild size="sm">
            <Link to={`/finance/tasks/${task.id}`}>Confirmar pagamento</Link>
          </Button>
        ) : null}
      </CardContent>
    </Card>
  )
}
