import type {
  AgentChatResponse,
  Cart,
  EvalTokenPayload,
  Order,
  OrderPreview,
  Profile,
} from '../types/api'

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? ''

function parseErrorMessage(body: unknown, fallback: string): string {
  if (typeof body === 'object' && body !== null) {
    const detail = (body as { detail?: unknown }).detail
    if (typeof detail === 'string') return detail
    if (typeof detail === 'object' && detail !== null) {
      const msg = (detail as { message?: unknown }).message
      if (typeof msg === 'string') return msg
    }
  }
  return fallback
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string> | undefined) ?? {}),
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })
  const text = await res.text()
  let json: unknown = null
  if (text) {
    try {
      json = JSON.parse(text) as unknown
    } catch {
      if (!res.ok) {
        throw new Error(
          `Backend request failed (${res.status} ${res.statusText || 'Error'}). Ensure the FastAPI backend is running on http://127.0.0.1:8000.`,
        )
      }
      throw new Error('Received an unexpected non-JSON response from the server.')
    }
  }
  if (!res.ok) {
    throw new Error(parseErrorMessage(json, `Request failed (${res.status})`))
  }
  return json as T
}

export const api = {
  createEvalToken: (payload: EvalTokenPayload) =>
    request<{ token: string; token_type: string; expires_at: string }>('/api/eval/token', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getProfile: (token: string) => request<Profile>('/api/profile', { method: 'GET' }, token),

  updateProfile: (token: string, payload: Partial<EvalTokenPayload>) =>
    request<Profile>('/api/profile', { method: 'PUT', body: JSON.stringify(payload) }, token),

  sendChat: (token: string, message: string) =>
    request<AgentChatResponse>('/api/agent/chat', {
      method: 'POST',
      body: JSON.stringify({ message }),
    }, token),

  getCart: (token: string) => request<Cart>('/api/cart', { method: 'GET' }, token),

  addCartItem: (token: string, dishId: string, quantity = 1) =>
    request<Cart>('/api/cart/items', {
      method: 'POST',
      body: JSON.stringify({ dish_id: dishId, quantity }),
    }, token),

  updateCartItem: (token: string, itemId: string, quantity: number) =>
    request<Cart>(`/api/cart/items/${itemId}`, {
      method: 'PATCH',
      body: JSON.stringify({ quantity }),
    }, token),

  removeCartItem: (token: string, itemId: string) =>
    request<Cart>(`/api/cart/items/${itemId}`, { method: 'DELETE' }, token),

  previewOrder: (
    token: string,
    payload: { delivery_latitude?: number | null; delivery_longitude?: number | null; delivery_address?: string | null } = {},
  ) =>
    request<OrderPreview>('/api/orders/preview', {
      method: 'POST',
      body: JSON.stringify(payload),
    }, token),

  placeOrder: (
    token: string,
    payload: { confirmation_id: string; explicit_confirm: boolean; high_value_confirmed: boolean; delivery_address?: string | null },
  ) =>
    request<Order>('/api/orders/place', {
      method: 'POST',
      body: JSON.stringify(payload),
    }, token),

  getOrder: (token: string, orderId: string) =>
    request<Order>(`/api/orders/${orderId}`, { method: 'GET' }, token),

  advanceOrder: (token: string, orderId: string) =>
    request<Order>(`/api/orders/${orderId}/advance`, { method: 'POST', body: JSON.stringify({}) }, token),

  cancelOrder: (token: string, orderId: string, reason?: string) =>
    request<Order>(`/api/orders/${orderId}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }, token),
}
