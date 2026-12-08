const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
const ACCESS_TOKEN_KEY = 'kharcha_access_token'
const REFRESH_TOKEN_KEY = 'kharcha_refresh_token'
const SESSION_EXPIRED_EVENT = 'kharcha:session-expired'
let refreshInProgress

export class ApiError extends Error {
  constructor(message, { status, code, fields } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields || {}
  }
  
}

export function saveSession(data, remember = false) {
  if (!data?.access_token || !data?.refresh_token) {
    throw new ApiError('The server returned an incomplete sign-in response.')
  }
  const storage = remember ? localStorage : sessionStorage
  const otherStorage = remember ? sessionStorage : localStorage
  storage.setItem(ACCESS_TOKEN_KEY, data.access_token)
  storage.setItem(REFRESH_TOKEN_KEY, data.refresh_token)
  storage.setItem('kharcha_user', JSON.stringify(data.user || {}))
  localStorage.removeItem('student_finance_onboarding')
  sessionStorage.removeItem('student_finance_user')
  otherStorage.removeItem(ACCESS_TOKEN_KEY)
  otherStorage.removeItem(REFRESH_TOKEN_KEY)
  otherStorage.removeItem('kharcha_user')
}

export function clearSession() {
  sessionStorage.removeItem(ACCESS_TOKEN_KEY)
  sessionStorage.removeItem(REFRESH_TOKEN_KEY)
  sessionStorage.removeItem('kharcha_user')
  sessionStorage.removeItem('student_finance_user')
  localStorage.removeItem(ACCESS_TOKEN_KEY)
  localStorage.removeItem(REFRESH_TOKEN_KEY)
  localStorage.removeItem('kharcha_user')
  localStorage.removeItem('student_finance_onboarding')
  window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
}

export function hasStoredSession() {
  return Boolean(storedToken(ACCESS_TOKEN_KEY) || storedToken(REFRESH_TOKEN_KEY))
}

export async function logout() {
  let error = null
  try {
    if (storedToken(ACCESS_TOKEN_KEY)) await apiRequest('/auth/logout/', { method: 'POST' })
  } catch (logoutError) {
    error = logoutError
  } finally {
    clearSession()
  }
  return { serverRevoked: !error, error }
}

function storedToken(key) {
  return sessionStorage.getItem(key) || localStorage.getItem(key)
}

async function refreshSession() {
  const refreshToken = storedToken(REFRESH_TOKEN_KEY)
  if (!refreshToken) return null
  if (!refreshInProgress) {
    refreshInProgress = (async () => {
      const remember = Boolean(localStorage.getItem(REFRESH_TOKEN_KEY))
      try {
        const response = await fetch(`${API_BASE_URL}/auth/refresh/`, {
          method: 'POST',
          credentials: 'include',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refreshToken }),
        })
        const payload = await response.json().catch(() => null)
        if (!response.ok) {
          if (response.status === 401) clearSession()
          return null
        }
        if (!payload?.data?.access_token || !payload?.data?.refresh_token) {
          clearSession()
          return null
        }
        saveSession(payload.data, remember)
        return payload.data.access_token
      } catch {
        return null
      } finally {
        refreshInProgress = undefined
      }
    })()
  }
  return refreshInProgress
}

function fieldMessage(fields) {
  const collect = (value) => {
    if (typeof value === 'string') return [value]
    if (Array.isArray(value)) return value.flatMap(collect)
    if (value && typeof value === 'object') return Object.values(value).flatMap(collect)
    return []
  }
  return collect(fields)[0]
}

export async function apiRequest(path, options = {}) {
  const { responseType, ...requestOptions } = options
  const basePath = new URL(API_BASE_URL, window.location.origin).pathname.replace(/\/$/, '')
  const requestPath = path.startsWith(`${basePath}/`) ? path.slice(basePath.length) : path
  const token = storedToken(ACCESS_TOKEN_KEY)
  const headers = new Headers(options.headers || {})
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (token && !headers.has('Authorization')) headers.set('Authorization', `Bearer ${token}`)

  const send = (authorizationToken) => {
    const requestHeaders = new Headers(headers)
    if (authorizationToken) requestHeaders.set('Authorization', `Bearer ${authorizationToken}`)
    else requestHeaders.delete('Authorization')
    return fetch(`${API_BASE_URL}${requestPath}`, {
      ...requestOptions,
      credentials: options.credentials ?? 'include',
      headers: requestHeaders,
    })
  }

  let response
  try {
    response = await send(token)
    const authRoutesWithoutRefresh = ['/auth/login/', '/auth/register/', '/auth/google/', '/auth/refresh/', '/auth/forgot-password/', '/auth/reset-password/']
    if (response.status === 401 && !authRoutesWithoutRefresh.some((route) => requestPath.startsWith(route))) {
      const currentToken = storedToken(ACCESS_TOKEN_KEY)
      const refreshedToken = currentToken !== token ? currentToken : await refreshSession()
      if (refreshedToken) {
        response = await send(refreshedToken)
        if (response.status === 401) clearSession()
      } else if (!storedToken(REFRESH_TOKEN_KEY)) {
        clearSession()
      }
    }
  } catch {
    if (options.signal?.aborted) throw new DOMException('The request was aborted.', 'AbortError')
    throw new ApiError('Unable to reach the server. Check that the backend is running.')
  }

  const payload = response.ok && responseType === 'blob'
    ? await response.blob()
    : await response.json().catch(() => null)
  if (!response.ok) {
    const apiError = payload?.error
    throw new ApiError(
      fieldMessage(apiError?.fields) || apiError?.message || payload?.detail || `Request failed (${response.status}).`,
      { status: response.status, code: apiError?.code, fields: apiError?.fields },
    )
  }
  return payload
}

export function checkApiHealth() {
  return apiRequest('/health/')
}
