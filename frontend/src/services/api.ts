import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { getTenantRequestHeaders } from '@/services/tenant'

/** Em desenvolvimento usa proxy Vite (`/api/v1`); em produção define VITE_API_URL. */
export const API_URL = import.meta.env.VITE_API_URL || '/api/v1'

export const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: false,
  timeout: 30_000,
})

/** Cliente sem interceptores — evita loops no refresh. */
export const authApi = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30_000,
})

const INVALID_TOKENS = new Set(['', 'undefined', 'null'])

export function getAccessToken(): string | null {
  const token = localStorage.getItem('access_token')
  if (!token || INVALID_TOKENS.has(token)) return null
  return token
}

export function getRefreshToken(): string | null {
  const token = localStorage.getItem('refresh_token')
  if (!token || INVALID_TOKENS.has(token)) return null
  return token
}

export function clearSession(): void {
  localStorage.removeItem('access_token')
  localStorage.removeItem('refresh_token')
}

function isAuthRoute(url?: string): boolean {
  if (!url) return false
  return url.includes('/auth/login') || url.includes('/auth/refresh')
}

function redirectToLogin(): void {
  if (!window.location.pathname.startsWith('/login')) {
    window.location.href = '/login'
  }
}

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = getAccessToken()
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`
  }
  const tenantHeaders = getTenantRequestHeaders()
  if (config.headers && Object.keys(tenantHeaders).length > 0) {
    Object.assign(config.headers, tenantHeaders)
  }
  if (config.data instanceof FormData && config.headers) {
    delete config.headers['Content-Type']
  }
  return config
})

let isRefreshing = false
let failedQueue: Array<{
  resolve: (token: string) => void
  reject: (error: unknown) => void
}> = []

const processQueue = (error: unknown, token: string | null = null) => {
  failedQueue.forEach((promise) => {
    if (error) {
      promise.reject(error)
    } else if (token) {
      promise.resolve(token)
    }
  })
  failedQueue = []
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean }

    if (error.response?.status !== 401 || !originalRequest || originalRequest._retry) {
      return Promise.reject(error)
    }

    if (isAuthRoute(originalRequest.url)) {
      return Promise.reject(error)
    }

    if (isRefreshing) {
      return new Promise((resolve, reject) => {
        failedQueue.push({
          resolve: (token: string) => {
            if (originalRequest.headers) {
              originalRequest.headers.Authorization = `Bearer ${token}`
            }
            resolve(api(originalRequest))
          },
          reject,
        })
      })
    }

    originalRequest._retry = true
    isRefreshing = true

    const refreshToken = getRefreshToken()
    if (!refreshToken) {
      clearSession()
      redirectToLogin()
      isRefreshing = false
      return Promise.reject(error)
    }

    try {
      const { data } = await authApi.post<{ access_token: string; refresh_token: string }>(
        '/auth/refresh',
        { refresh_token: refreshToken }
      )

      localStorage.setItem('access_token', data.access_token)
      localStorage.setItem('refresh_token', data.refresh_token)

      if (originalRequest.headers) {
        originalRequest.headers.Authorization = `Bearer ${data.access_token}`
      }

      processQueue(null, data.access_token)
      return api(originalRequest)
    } catch (refreshError) {
      processQueue(refreshError, null)
      clearSession()
      redirectToLogin()
      return Promise.reject(refreshError)
    } finally {
      isRefreshing = false
    }
  }
)
