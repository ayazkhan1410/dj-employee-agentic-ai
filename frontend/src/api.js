import { EventSource } from 'eventsource'

function getApiUrl() {
  if (import.meta.env.VITE_API_URL) return import.meta.env.VITE_API_URL
  const { protocol, hostname } = window.location
  return `${protocol}//${hostname}:9000`
}

const API_URL = getApiUrl()

export function openAgentLogStream() {
  const path = '/api/events/'
  return new EventSource(API_URL + path, {
    fetch: (_, options) => authenticatedFetch(path, options),
  })
}

export function saveSession(data) {
  localStorage.setItem('access', data.access)
  localStorage.setItem('refresh', data.refresh)
  localStorage.setItem('user', JSON.stringify(data.user))
}

function clearAuth() {
  localStorage.removeItem('access')
  localStorage.removeItem('refresh')
  localStorage.removeItem('user')
}

// Refresh tokens are single-use (rotated), so parallel 401s must share one refresh call.
let refreshing = null
function refreshAccessToken() {
  refreshing ??= requestNewTokens().finally(() => { refreshing = null })
  return refreshing
}

async function requestNewTokens() {
  const refresh = localStorage.getItem('refresh')
  if (!refresh) return null

  const response = await fetch(`${API_URL}/api/token/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh }),
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok || !data.access) {
    clearAuth()
    return null
  }

  localStorage.setItem('access', data.access)
  if (data.refresh) localStorage.setItem('refresh', data.refresh)
  return data.access
}

function extractError(data) {
  if (!data) return 'Something went wrong'
  if (typeof data.message === 'string') return data.message
  if (typeof data.detail === 'string') return data.detail
  if (Array.isArray(data.detail)) return data.detail.join(' ')
  return (
    data.email?.[0] ||
    data.password?.[0] ||
    data.name?.[0] ||
    data.non_field_errors?.[0] ||
    'Something went wrong'
  )
}

async function authenticatedFetch(path, options, retry = true) {
  const headers = { ...options.headers }

  const token = localStorage.getItem('access')
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers,
  })

  if (response.status === 401 && retry && !path.includes('/api/auth/login')) {
    if (options.signal?.aborted) return response
    const current = localStorage.getItem('access')
    const nextAccess = current && current !== token ? current : await refreshAccessToken()
    if (nextAccess) {
      return authenticatedFetch(path, options, false)
    }
    clearAuth()
    if (!window.location.pathname.startsWith('/login')) {
      window.location.assign('/login')
    }
    throw new Error('Session expired. Please sign in again.')
  }

  return response
}

async function request(path, options = {}) {
  const response = await authenticatedFetch(path, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options.headers },
  })
  if (response.status === 204) return null

  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(extractError(data))
  }
  return data
}

// Blacklists the refresh token on the server, then forgets the session. Signs out locally even if offline.
export async function logoutSession() {
  const refresh = localStorage.getItem('refresh')
  clearAuth()
  if (!refresh) return
  await fetch(`${API_URL}/api/auth/logout/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh }),
  }).catch(() => {})
}

export function signup({ name, email, password }) {
  return request('/api/auth/signup/', {
    method: 'POST',
    body: JSON.stringify({ name, email, password }),
  })
}

export function login({ email, password }) {
  return request('/api/auth/login/', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
}

export function me() {
  return request('/api/auth/me/')
}

export function getDashboard() {
  return request('/api/orders/dashboard/')
}

function toQuery(params = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      query.set(key, value)
    }
  })
  const text = query.toString()
  return text ? `?${text}` : ''
}

export function listOrders(params = {}) {
  return request(`/api/orders/${toQuery(params)}`)
}

export function getOrder(id) {
  return request(`/api/orders/${id}/`)
}

export function createOrder(payload) {
  return request('/api/orders/', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateOrder(id, payload) {
  return request(`/api/orders/${id}/`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export function patchOrder(id, payload) {
  return request(`/api/orders/${id}/`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteOrder(id) {
  return request(`/api/orders/${id}/`, {
    method: 'DELETE',
  })
}

export function getAgentLogsDashboard(params, signal) {
  return request(`/api/support/agent-logs/${toQuery(params)}`, { signal })
}

export function getConversations(params, signal) {
  return request(`/api/support/conversations/${toQuery(params)}`, { signal })
}

export function getConversation({ id, ...params }, signal) {
  return request(`/api/support/conversations/${encodeURIComponent(id)}/${toQuery(params)}`, { signal })
}

export function getChatSupport() {
  return request('/api/support/chat/')
}

export function sendChatSupport({ message }) {
  return request('/api/support/chat/', {
    method: 'POST',
    body: JSON.stringify({ message }),
  })
}

export function getOrderChatSupport(orderId) {
  return request(`/api/support/chat/${orderId}/`)
}

export function sendOrderChatSupport(orderId, { message, streamId }) {
  return request(`/api/support/chat/${orderId}/`, {
    method: 'POST',
    body: JSON.stringify({ message, stream_id: streamId }),
  })
}

// Subscribe before sending, including for a new chat with no conversation ID yet.
export async function streamOrderChat(orderId, message, onDraft, signal) {
  const streamId = crypto.randomUUID?.()
  if (!streamId) return sendOrderChatSupport(orderId, { message })

  const stream = openAgentLogStream()
  let timer
  let draft = ''
  const close = () => stream.close()
  signal.addEventListener('abort', close)
  try {
    stream.addEventListener('chat_message_chunk', event => {
      const chunk = JSON.parse(event.data)
      if (chunk.stream_id !== streamId || signal.aborted) return
      if (chunk.phase === 'tool') {
        draft = ''
        onDraft('Checking your order…', true)
      } else {
        draft += chunk.text
        onDraft(draft, false)
      }
    })
    // If SSE is unavailable, the POST still returns the complete, saved reply.
    await new Promise(resolve => {
      timer = setTimeout(resolve, 1500)
      stream.addEventListener('stream-open', resolve, { once: true })
      stream.onerror = () => {
        close()
        resolve()
      }
    })
    signal.throwIfAborted()
    return await sendOrderChatSupport(orderId, { message, streamId })
  } finally {
    clearTimeout(timer)
    signal.removeEventListener('abort', close)
    close()
  }
}
