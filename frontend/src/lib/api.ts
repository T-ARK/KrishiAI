const configuredApiBase = import.meta.env.VITE_API_BASE_URL
export const API_BASE_URL =
  configuredApiBase !== undefined
    ? configuredApiBase.trim().replace(/\/$/, '')
    : import.meta.env.DEV
      ? 'http://localhost:8000'
      : ''

const SAFE_DATA_IMAGE_RE = /^data:image\/(?:png|jpeg|webp);base64,[A-Za-z0-9+/]+={0,2}$/i
const SAFE_BLOB_URL_RE = /^blob:(?:https?:\/\/[^\s"'<>]+|null\/[A-Za-z0-9-]+)$/i
const SAFE_RELATIVE_ASSET_RE = /^\/(?:api\/files|uploads|images)\/[^\s\\]*$/

export function resolveAssetUrl(pathOrUrl: string | null | undefined): string {
  if (!pathOrUrl) return ''
  const raw = pathOrUrl.trim()
  if (!raw || /[\u0000-\u001F\u007F]/.test(raw)) return ''
  if (raw.startsWith('//') || raw.startsWith('/\\')) return ''

  if (/^data:/i.test(raw)) {
    return SAFE_DATA_IMAGE_RE.test(raw) ? raw : ''
  }

  if (/^blob:/i.test(raw)) {
    return SAFE_BLOB_URL_RE.test(raw) ? raw : ''
  }

  if (/^https?:/i.test(raw)) {
    try {
      const parsed = new URL(raw)
      if (parsed.protocol === 'https:') {
        return parsed.toString()
      }
      if (parsed.protocol === 'http:') {
        const isSameOrigin =
          typeof window !== 'undefined' && parsed.origin === window.location.origin
        if (import.meta.env.DEV || isSameOrigin) {
          return parsed.toString()
        }
      }
    } catch {
      return ''
    }
    return ''
  }

  if (SAFE_RELATIVE_ASSET_RE.test(raw)) {
    if (raw.startsWith('/images/')) {
      return raw
    }
    return `${API_BASE_URL}${raw}`
  }

  return ''
}

const TOKEN_STORAGE_KEY = 'krishiai_token'

export function getToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_STORAGE_KEY)
  } catch {
    return null
  }
}

export function setToken(token: string | null) {
  try {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
    if (token) {
      sessionStorage.setItem(TOKEN_STORAGE_KEY, token)
    } else {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY)
    }
  } catch {
    // ignore storage errors
  }
}

export class ApiError extends Error {
  status: number
  code?: string
  requestId?: string
  constructor(status: number, message: string, code?: string, requestId?: string) {
    super(message)
    this.status = status
    this.code = code
    this.requestId = requestId
  }
}

const STATUS_FALLBACK_MESSAGES: Record<number, string> = {
  400: 'Please verify your entered values and try again.',
  401: 'Your session has expired or credentials are invalid. Please sign in again.',
  403: 'You do not have permission to perform this action.',
  404: 'The requested record or resource was not found.',
  409: 'A record with this information already exists.',
  413: 'Uploaded file exceeds the maximum allowed size limit.',
  422: 'Some form fields need correction before continuing.',
  429: 'Too many requests in a short window. Please wait a few seconds and try again.',
  500: 'An unexpected server error occurred. Please try again shortly.',
  502: 'An upstream agricultural data service is temporarily unavailable.',
  503: 'Service temporarily busy or database unavailable. Please retry in a moment.',
  504: 'The server took too long to respond. Please retry.',
}

const HTML_TAG_RE = /^\s*<|<\/?[a-z][a-z0-9-]*(?:\s[^>]*)?>/i

function sanitizeApiErrorText(raw: unknown): string | null {
  if (typeof raw !== 'string') return null
  const normalized = raw.replace(/[\u0000-\u001F\u007F]+/g, ' ').replace(/\s+/g, ' ').trim()
  if (!normalized || normalized.length > 600 || HTML_TAG_RE.test(raw)) {
    return null
  }
  return normalized.length > 300 ? `${normalized.slice(0, 297)}...` : normalized
}

function formatApiError(status: number, data: any): string {
  if (Array.isArray(data?.detail)) {
    const msgs = data.detail
      .map((item: any) => {
        if (typeof item === 'string') return sanitizeApiErrorText(item)
        const loc = Array.isArray(item?.loc) ? item.loc.slice(1).join('.') : ''
        const msg = sanitizeApiErrorText(item?.msg)
        if (!msg) return null
        return loc ? `${loc}: ${msg}` : msg
      })
      .filter((m: unknown): m is string => typeof m === 'string' && m.length > 0)
    if (msgs.length) {
      const joined = msgs.join('; ')
      return joined.length > 300 ? `${joined.slice(0, 297)}...` : joined
    }
  }
  const detailText = sanitizeApiErrorText(data?.detail)
  if (detailText) {
    return detailText
  }
  const msgText = sanitizeApiErrorText(data?.message)
  if (msgText) {
    return msgText
  }
  return STATUS_FALLBACK_MESSAGES[status] || `Request failed (${status}).`
}

function notifyUnauthorizedIfNeeded(status: number, path: string) {
  if (status === 401 && path !== '/api/auth/login' && path !== '/api/auth/register') {
    setToken(null)
    window.dispatchEvent(new CustomEvent('krishiai:unauthorized'))
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken()
  const headers = new Headers(options.headers || {})

  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const controller = new AbortController()
  const timeoutId = window.setTimeout(() => controller.abort(), 30000)

  let res: Response
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
      signal: options.signal ?? controller.signal,
    })
  } catch (err: any) {
    if (err?.name === 'AbortError') {
      throw new ApiError(408, 'Request timed out. Please check your connection and try again.', 'TIMEOUT')
    }
    throw new ApiError(
      0,
      'Unable to reach the KrishiAI server. Check your internet connection or server status.',
      'NETWORK_ERROR',
    )
  } finally {
    window.clearTimeout(timeoutId)
  }

  if (res.status === 204) {
    return undefined as T
  }

  const contentType = (res.headers.get('content-type') || '').toLowerCase()
  let data: any = null
  const text = await res.text()
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = null
    }
  }

  if (!res.ok) {
    const detail = formatApiError(res.status, data)
    notifyUnauthorizedIfNeeded(res.status, path)
    throw new ApiError(res.status, detail, data?.error_code, data?.request_id)
  }

  if (text && data === null && contentType.includes('text/html')) {
    throw new ApiError(
      502,
      'API returned HTML instead of JSON. Check VITE_API_BASE_URL or backend API routing on your host.',
      'INVALID_API_RESPONSE',
    )
  }

  return data as T
}

function uploadWithProgress<T>(
  path: string,
  formData: FormData,
  onProgress?: (percent: number) => void,
): Promise<T> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${API_BASE_URL}${path}`)
    const token = getToken()
    if (token) {
      xhr.setRequestHeader('Authorization', `Bearer ${token}`)
    }

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable && onProgress) {
        onProgress(Math.round((evt.loaded / evt.total) * 100))
      }
    }

    xhr.onload = () => {
      let data: any = null
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : null
      } catch {
        data = null
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress?.(100)
        resolve(data as T)
      } else {
        const detail = formatApiError(xhr.status, data)
        notifyUnauthorizedIfNeeded(xhr.status, path)
        reject(new ApiError(xhr.status, detail, data?.error_code, data?.request_id))
      }
    }

    xhr.onerror = () => reject(new ApiError(0, 'Network error during file upload.'))
    xhr.send(formData)
  })
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, {
      method: 'POST',
      body: body instanceof FormData ? body : body !== undefined ? JSON.stringify(body) : undefined,
    }),
  put: <T>(path: string, body?: unknown) =>
    request<T>(path, {
      method: 'PUT',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  patch: <T>(path: string, body?: unknown) =>
    request<T>(path, {
      method: 'PATCH',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  delete: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
  uploadWithProgress,
}
