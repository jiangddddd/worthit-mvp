export class ApiError extends Error {
  code: string
  status: number
  constructor(status: number, code: string, message: string) { super(message); this.code = code; this.status = status }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  const response = await fetch(`/api/v1${path}`, { ...options, headers, credentials: 'include' })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new ApiError(response.status, data?.error?.code || 'REQUEST_FAILED', data?.error?.message || '请求失败，请稍后重试')
  return data as T
}

export async function ensureSession() {
  try { return await api('/sessions/me') } catch (error) {
    if (error instanceof ApiError && error.status === 401) return api('/sessions/guest', { method: 'POST', body: '{}' })
    throw error
  }
}

export function json(method: string, body: unknown, adminToken?: string): RequestInit {
  const headers: Record<string, string> = {}
  if (adminToken) headers['X-Admin-Token'] = adminToken
  return { method, body: JSON.stringify(body), headers }
}

export function adminHeaders(token: string): RequestInit { return { headers: { 'X-Admin-Token': token } } }
export function formatDate(value: string | null | undefined) {
  if (!value) return '尚未审核'
  return new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit' }).format(new Date(value))
}
export function money(value: number | null | undefined) { return value == null ? '—' : `¥${new Intl.NumberFormat('zh-CN').format(value)}` }
