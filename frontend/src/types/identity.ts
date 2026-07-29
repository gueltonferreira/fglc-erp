/**
 * Global Identity & Membership types (Phase 2.3).
 */

export interface GlobalUser {
  id: string;
  email: string;
  full_name: string;
  phone: string | null;
  status: 'active' | 'disabled';
  email_verified_at: string | null;
  last_login_at: string | null;
  must_change_password: boolean;
  mfa_enabled: boolean;
}

export interface TenantMembership {
  id: string;
  tenant_id: string;
  global_user_id: string;
  status: 'invited' | 'active' | 'disabled';
  is_owner: boolean;
  default_role_code: string | null;
  joined_at: string | null;
  invited_at: string | null;
}

export interface TenantListItem {
  tenant_id: string;
  tenant_name: string;
  tenant_slug: string;
  membership_id: string;
  is_owner: boolean;
  role_code: string | null;
}

export interface Invitation {
  id: string;
  tenant_id: string;
  email: string;
  role_codes: string[] | null;
  status: 'pending' | 'accepted' | 'expired' | 'revoked';
  expires_at: string;
  accepted_at: string | null;
}

export interface SessionContext {
  legacy_user_id: string;
  legacy_role: string | null;
  tenant_id: string | null;
  global_identity_enabled: boolean;
  global_user_id?: string;
  global_user_email?: string;
  resolved_tenant_id?: string;
  resolved_tenant_slug?: string;
}
