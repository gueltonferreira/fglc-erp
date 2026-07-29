/**
 * Identity & membership API services (Phase 2.3).
 */

import { api } from '@/services/api';
import type { GlobalUser, TenantListItem, Invitation, SessionContext, TenantMembership } from '@/types/identity';

export const identityService = {
  getMe: () => api.get<GlobalUser>('/identity/me').then((r) => r.data),
  updateMe: (data: { full_name?: string; phone?: string }) =>
    api.patch<GlobalUser>('/identity/me', data).then((r) => r.data),
  getMyTenants: () => api.get<TenantListItem[]>('/identity/me/tenants').then((r) => r.data),
};

export const tenantAuthService = {
  listTenants: () => api.get<TenantListItem[]>('/auth/tenants').then((r) => r.data),
  selectTenant: (tenantId: string) =>
    api.post('/auth/select-tenant', { tenant_id: tenantId }).then((r) => r.data),
  switchTenant: (tenantId: string) =>
    api.post('/auth/switch-tenant', { tenant_id: tenantId }).then((r) => r.data),
  getSessionContext: () => api.get<SessionContext>('/auth/session-context').then((r) => r.data),
};

export const membersService = {
  list: () => api.get<TenantMembership[]>('/tenant/members').then((r) => r.data),
  get: (id: string) => api.get<TenantMembership>(`/tenant/members/${id}`).then((r) => r.data),
  activate: (id: string) => api.post(`/tenant/members/${id}/activate`).then((r) => r.data),
  suspend: (id: string) => api.post(`/tenant/members/${id}/suspend`).then((r) => r.data),
  terminate: (id: string) => api.post(`/tenant/members/${id}/terminate`).then((r) => r.data),
};

export const invitationsService = {
  list: () => api.get<Invitation[]>('/tenant/invitations').then((r) => r.data),
  create: (data: { email: string; role_codes?: string[] }) =>
    api.post<Invitation>('/tenant/invitations', data).then((r) => r.data),
  resend: (id: string) => api.post<Invitation>(`/tenant/invitations/${id}/resend`).then((r) => r.data),
  revoke: (id: string) => api.post<Invitation>(`/tenant/invitations/${id}/revoke`).then((r) => r.data),
  accept: (data: { token: string; password?: string; full_name?: string }) =>
    api.post('/auth/invitations/accept', data).then((r) => r.data),
};
