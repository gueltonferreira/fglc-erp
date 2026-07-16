import { PageHeader } from '@/components/common/PageHeader'
import { InteractiveDevelopmentMap } from '@/modules/gis/components/InteractiveDevelopmentMap'

export function MapPage() {
  return (
    <div className="page-stack flex min-h-[calc(100dvh-5.5rem)] flex-col">
      <PageHeader
        title="Mapa Operacional"
        description="Google Maps integrado ao módulo Lotes — cores em tempo real conforme reservas e vendas"
        size="compact"
      />
      <InteractiveDevelopmentMap className="min-h-0 flex-1" />
    </div>
  )
}
