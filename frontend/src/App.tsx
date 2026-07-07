import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from '@/contexts/AuthContext'
import { ThemeProvider } from '@/contexts/ThemeContext'
import { QueryProvider } from '@/components/providers/QueryProvider'
import { TooltipProvider } from '@/components/ui/tooltip'
import { Toaster } from '@/components/ui/sonner'
import { ProtectedShell } from '@/components/layout/ProtectedShell'
import { LoginPage } from '@/pages/LoginPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { DesignSystemPage } from '@/pages/DesignSystemPage'
import { DevelopmentsPage } from '@/pages/DevelopmentsPage'
import { ClientsPage } from '@/pages/ClientsPage'
import { LotsPage } from '@/pages/LotsPage'
import { UsersPage } from '@/pages/UsersPage'
import { LeadsPage } from '@/pages/crm/LeadsPage'
import { PipelinePage } from '@/pages/crm/PipelinePage'
import { AgendaPage } from '@/pages/crm/AgendaPage'
import { ContractsPage } from '@/pages/contracts/ContractsPage'
import { ContractDetailPage } from '@/pages/contracts/ContractDetailPage'
import { SalesPage } from '@/pages/sales/SalesPage'
import { SaleDetailPage } from '@/pages/sales/SaleDetailPage'
import { ReservationsPage } from '@/pages/reservations/ReservationsPage'
import { ReceiptsPage } from '@/pages/receipts/ReceiptsPage'
import { MapPage } from '@/pages/gis/MapPage'
import { DataImportPage } from '@/pages/admin/DataImportPage'
import { DemoPage } from '@/pages/DemoPage'
import { ProtectedRoute, PublicRoute } from '@/routes/ProtectedRoute'
import { PERMISSIONS } from '@/types/auth'

export default function App() {
  return (
    <ThemeProvider>
      <QueryProvider>
        <TooltipProvider delayDuration={150} skipDelayDuration={400}>
          <AuthProvider>
            <BrowserRouter>
              <Routes>
                <Route element={<PublicRoute />}>
                  <Route path="/login" element={<LoginPage />} />
                </Route>

                <Route element={<ProtectedRoute />}>
                  <Route element={<ProtectedShell />}>
                    <Route path="/dashboard" element={<DashboardPage />} />
                    <Route path="/design-system" element={<DesignSystemPage />} />

                    <Route element={<ProtectedRoute permission={PERMISSIONS.WORKFLOW_SALES_VIEW} />}>
                      <Route path="/demo" element={<DemoPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.LEADS_VIEW} />}>
                      <Route path="/crm/leads" element={<LeadsPage />} />
                      <Route path="/crm/pipeline" element={<PipelinePage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.CRM_AGENDA_VIEW} />}>
                      <Route path="/crm/agenda" element={<AgendaPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.DEVELOPMENTS_VIEW} />}>
                      <Route path="/developments" element={<DevelopmentsPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.MAP_VIEW} />}>
                      <Route path="/map" element={<MapPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.CLIENTS_VIEW} />}>
                      <Route path="/clients" element={<ClientsPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.LOTS_VIEW} />}>
                      <Route path="/lots" element={<LotsPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.WORKFLOW_SALES_VIEW} />}>
                      <Route path="/sales" element={<SalesPage />} />
                      <Route path="/sales/:id" element={<SaleDetailPage />} />
                      <Route path="/deals" element={<SalesPage />} />
                      <Route path="/deals/:id" element={<SaleDetailPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.CONTRACTS_VIEW} />}>
                      <Route path="/contracts" element={<ContractsPage />} />
                      <Route path="/contracts/:id" element={<ContractDetailPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.RESERVATIONS_VIEW} />}>
                      <Route path="/reservations" element={<ReservationsPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.RECEIPTS_VIEW} />}>
                      <Route path="/receipts" element={<ReceiptsPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.DATA_IMPORT_VIEW} />}>
                      <Route path="/admin/import" element={<DataImportPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.USERS_VIEW} />}>
                      <Route path="/users" element={<UsersPage />} />
                    </Route>
                  </Route>
                </Route>

                <Route path="/" element={<Navigate to="/dashboard" replace />} />
                <Route path="*" element={<Navigate to="/dashboard" replace />} />
              </Routes>
            </BrowserRouter>
          </AuthProvider>
          <Toaster />
        </TooltipProvider>
      </QueryProvider>
    </ThemeProvider>
  )
}
