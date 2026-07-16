import { api, authApi, clearSession, getAccessToken, getRefreshToken } from './api'
import type { AuthTokens, ChangePasswordInput, LoginCredentials, User, UserProfileInput } from '@/types/auth'

export const authService = {
  async login(credentials: LoginCredentials): Promise<AuthTokens> {
    const { data } = await authApi.post<AuthTokens>('/auth/login', credentials)
    return data
  },

  async logout(): Promise<void> {
    try {
      if (getAccessToken()) {
        await api.post('/auth/logout')
      }
    } finally {
      clearSession()
    }
  },

  async refreshSession(): Promise<AuthTokens | null> {
    const refreshToken = getRefreshToken()
    if (!refreshToken) return null
    try {
      const { data } = await authApi.post<AuthTokens>('/auth/refresh', {
        refresh_token: refreshToken,
      })
      this.saveTokens(data)
      return data
    } catch {
      clearSession()
      return null
    }
  },

  async getMe(): Promise<User> {
    const { data } = await api.get<User>('/auth/me')
    return data
  },

  async changePassword(payload: ChangePasswordInput): Promise<void> {
    await api.post('/auth/change-password', payload)
  },

  async updateProfile(payload: UserProfileInput): Promise<User> {
    const { data } = await api.patch<User>('/users/me', payload)
    return data
  },

  saveTokens(tokens: AuthTokens): void {
    localStorage.setItem('access_token', tokens.access_token)
    localStorage.setItem('refresh_token', tokens.refresh_token)
  },

  isAuthenticated(): boolean {
    return !!getAccessToken()
  },
}
