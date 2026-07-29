import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from '@/contexts/AuthContext'
import { TenantProvider } from '@/contexts/TenantProvider'
import { ThemeProvider } from '@/contexts/ThemeContext'
import { QueryProvider } from '@/components/providers/QueryProvider'
import { TooltipProvider } from '@/components/ui/tooltip'
import { Toaster } from '@/components/ui/sonner'
import { ProtectedShell } from '@/components/layout/ProtectedShell'
import { LoginPage } from '@/pages/LoginPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { DevelopmentsPage } from '@/pages/DevelopmentsPage'
import { ClientsPage } from '@/pages/ClientsPage'
import { LotsPage } from '@/pages/LotsPage'
import { LotDetailPage } from '@/pages/LotDetailPage'
import { UsersPage } from '@/pages/UsersPage'
import { RolesPage } from '@/pages/RolesPage'
import { ProfilePage } from '@/pages/ProfilePage'
import { ChangePasswordPage } from '@/pages/ChangePasswordPage'
import { LeadsPage } from '@/pages/crm/LeadsPage'
import { PipelinePage } from '@/pages/crm/PipelinePage'
import { AgendaPage } from '@/pages/crm/AgendaPage'
import { DocumentLibraryPage } from '@/pages/documents/DocumentLibraryPage'
import { ContractsPage } from '@/pages/contracts/ContractsPage'
import { ContractDetailPage } from '@/pages/contracts/ContractDetailPage'
import { SalesPage } from '@/pages/sales/SalesPage'
import { SaleDetailPage } from '@/pages/sales/SaleDetailPage'
import { StartSaleFromLotPage } from '@/pages/sales/StartSaleFromLotPage'
import { ReservationsPage } from '@/pages/reservations/ReservationsPage'
import { ReceiptsPage } from '@/pages/receipts/ReceiptsPage'
import { MapPage } from '@/pages/gis/MapPage'
import { DataImportPage } from '@/pages/admin/DataImportPage'
import { AuditPage } from '@/pages/admin/AuditPage'
import { CompanySettingsPage } from '@/pages/settings/CompanySettingsPage'
import { ApprovalsInboxPage } from '@/pages/approvals/ApprovalsInboxPage'
import { ApprovalsHistoryPage } from '@/pages/approvals/ApprovalsHistoryPage'
import { ApprovalDetailPage } from '@/pages/approvals/ApprovalDetailPage'
import { ApprovalPoliciesPage } from '@/pages/approvals/admin/ApprovalPoliciesPage'
import { ApprovalEscalationsPage } from '@/pages/approvals/admin/ApprovalEscalationsPage'
import { ApprovalDelegationsPage } from '@/pages/approvals/admin/ApprovalDelegationsPage'
import {
  FinanceTaskDetailPage,
  FinanceTasksQueuePage,
} from '@/pages/finance/FinanceTasksQueuePage'
import { PostSaleServicesPage } from '@/pages/post-sale/PostSaleServicesPage'
import { DevelopmentObligationsPage } from '@/pages/development-obligations/DevelopmentObligationsPage'
import { SettlementsPage } from '@/pages/settlements/SettlementsPage'
import { ProtectedRoute, PublicRoute } from '@/routes/ProtectedRoute'
import { PERMISSIONS } from '@/types/auth'

export default function App() {
  return (
    <ThemeProvider>
      <QueryProvider>
        <TooltipProvider delayDuration={150} skipDelayDuration={400}>
          <AuthProvider>
            <TenantProvider>
              <BrowserRouter>
              <Routes>
                <Route element={<PublicRoute />}>
                  <Route path="/login" element={<LoginPage />} />
                </Route>

                <Route element={<ProtectedRoute />}>
                  <Route path="/change-password" element={<ChangePasswordPage />} />
                  <Route element={<ProtectedShell />}>
                    <Route path="/dashboard" element={<DashboardPage />} />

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
                      <Route path="/lots/:id" element={<LotDetailPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.WORKFLOW_SALES_CREATE} />}>
                      <Route path="/sales/start" element={<StartSaleFromLotPage />} />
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

                    <Route element={<ProtectedRoute permission={PERMISSIONS.DOCUMENTS_VIEW} />}>
                      <Route path="/documents/library" element={<DocumentLibraryPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.FINANCE_TASKS_VIEW} />}>
                      <Route path="/finance/tasks" element={<FinanceTasksQueuePage />} />
                      <Route path="/finance/tasks/:id" element={<FinanceTaskDetailPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.SERVICES_VIEW} />}>
                      <Route path="/post-sale/services" element={<PostSaleServicesPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.DATA_IMPORT_VIEW} />}>
                      <Route path="/admin/import" element={<DataImportPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.SETTLEMENTS_VIEW} />}>
                      <Route path="/admin/settlements" element={<SettlementsPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.DEVELOPMENT_OBLIGATIONS_VIEW} />}>
                      <Route
                        path="/admin/development-obligations"
                        element={<DevelopmentObligationsPage />}
                      />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.AUDIT_VIEW} />}>
                      <Route path="/admin/audit" element={<AuditPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.SETTINGS_VIEW} />}>
                      <Route path="/settings/company" element={<CompanySettingsPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.APPROVALS_MANAGE} />}>
                      <Route path="/approvals/admin/policies" element={<ApprovalPoliciesPage />} />
                      <Route path="/approvals/admin/escalations" element={<ApprovalEscalationsPage />} />
                      <Route path="/approvals/admin/delegations" element={<ApprovalDelegationsPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.APPROVALS_VIEW} />}>
                      <Route path="/approvals/inbox" element={<ApprovalsInboxPage />} />
                      <Route path="/approvals/history" element={<ApprovalsHistoryPage />} />
                      <Route path="/approvals/:id" element={<ApprovalDetailPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.USERS_VIEW} />}>
                      <Route path="/users" element={<UsersPage />} />
                    </Route>

                    <Route element={<ProtectedRoute permission={PERMISSIONS.ROLES_MANAGE} />}>
                      <Route path="/roles" element={<RolesPage />} />
                    </Route>

                    <Route path="/profile" element={<ProfilePage />} />
                  </Route>
                </Route>

                <Route path="/" element={<Navigate to="/dashboard" replace />} />
                <Route path="*" element={<Navigate to="/dashboard" replace />} />
              </Routes>
              </BrowserRouter>
            </TenantProvider>
          </AuthProvider>
          <Toaster />
        </TooltipProvider>
      </QueryProvider>
    </ThemeProvider>
  )
}
