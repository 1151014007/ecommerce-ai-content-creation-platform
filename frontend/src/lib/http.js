export class ApiError extends Error {
  constructor(status, data) { super(data.message || '请求未完成，请稍后重试'); this.status = status; this.code = data.code; this.details = data.details }
}

export function csrfToken() {
  return document.cookie.split('; ').find(row => row.startsWith('creator_csrf='))?.slice(13) || ''
}

export async function request(path, options = {}) {
  const headers = { ...options.headers }
  let body = options.body
  if (body && !(body instanceof FormData)) { headers['Content-Type'] = 'application/json'; body = JSON.stringify(body) }
  if (options.method && !['GET', 'HEAD'].includes(options.method)) headers['X-CSRF-Token'] = csrfToken()
  const response = await fetch(`/api/v1${path}`, { ...options, body, headers, credentials: 'include' })
  const data = response.status === 204 ? null : await response.json().catch(() => ({}))
  if (!response.ok) {
    if (response.status === 401 && path !== '/auth/login') window.dispatchEvent(new CustomEvent('auth:expired'))
    throw new ApiError(response.status, data || {})
  }
  return data
}

export const auth = {
  me: () => request('/auth/me'),
  login: (username, password) => request('/auth/login', { method: 'POST', body: { username, password } }),
  logout: () => request('/auth/logout', { method: 'POST' }),
}

export async function downloadFile(path, filename, options = {}) {
  const headers = { ...options.headers }
  if (options.method && options.method !== 'GET') { headers['X-CSRF-Token'] = csrfToken(); headers['Content-Type'] = 'application/json' }
  const response = await fetch(`/api/v1${path}`, { ...options, body: options.body ? JSON.stringify(options.body) : undefined, headers, credentials: 'include' })
  if (!response.ok) throw new ApiError(response.status, await response.json().catch(() => ({})))
  const url = URL.createObjectURL(await response.blob()), link = document.createElement('a')
  link.href = url; link.download = filename; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000)
}
