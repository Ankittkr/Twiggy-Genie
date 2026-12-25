import { create } from 'zustand'
import { api } from '../lib/api'
import type {
  Cart,
  ChatMessage,
  EvalTokenPayload,
  Order,
  OrderPreview,
  Profile,
  ToolTrace,
} from '../types/api'

interface GenieState {
  token: string | null
  profile: Profile | null
  messages: ChatMessage[]
  cart: Cart | null
  pendingPreview: OrderPreview | null
  activeOrder: Order | null
  agentStage: string
  traces: ToolTrace[]
  lastLatencyMs: number | null
  errors: string[]
  loading: boolean
  chatLoading: boolean
  actionError: string | null

  initSession: (payload: EvalTokenPayload) => Promise<void>
  sendMessage: (text: string) => Promise<void>
  refreshCart: () => Promise<void>
  addDishToCart: (dishId: string, quantity?: number) => Promise<void>
  updateItemQty: (itemId: string, quantity: number) => Promise<void>
  removeItem: (itemId: string) => Promise<void>
  previewCurrentCart: () => Promise<void>
  confirmOrder: (highValueConfirmed: boolean) => Promise<void>
  rejectPreview: () => void
  refreshOrder: () => Promise<void>
  advanceOrder: () => Promise<void>
  cancelActiveOrder: () => Promise<void>
  clearError: () => void
}

const msgId = () => `m_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`

export const useGenieStore = create<GenieState>((set, get) => ({
  token: null,
  profile: null,
  messages: [],
  cart: null,
  pendingPreview: null,
  activeOrder: null,
  agentStage: 'idle',
  traces: [],
  lastLatencyMs: null,
  errors: [],
  loading: false,
  chatLoading: false,
  actionError: null,

  initSession: async (payload) => {
    set({ loading: true, actionError: null })
    try {
      const { token } = await api.createEvalToken(payload)
      const [profile, cart] = await Promise.all([api.getProfile(token), api.getCart(token)])
      set({
        token,
        profile,
        cart,
        pendingPreview: null,
        activeOrder: null,
        traces: [],
        errors: [],
        lastLatencyMs: null,
        agentStage: 'ready',
        messages: [
          {
            id: msgId(),
            role: 'assistant',
            kind: 'message',
            content: `Session ready! Profile: **${profile.diet}** in **${profile.city}**${
              profile.allergens.length ? ` (avoiding: ${profile.allergens.join(', ')})` : ''
            }${profile.budget ? ` | Budget: ₹${profile.budget}` : ''}. Tell me what you'd like to eat!`,
            timestamp: new Date().toISOString(),
          },
        ],
        loading: false,
      })
    } catch (err) {
      set({
        loading: false,
        actionError: err instanceof Error ? err.message : 'Failed to create session.',
      })
    }
  },

  sendMessage: async (text) => {
    const { token } = get()
    if (!token || !text.trim()) return

    const userMsg: ChatMessage = {
      id: msgId(),
      role: 'user',
      content: text.trim(),
      timestamp: new Date().toISOString(),
    }
    set((s) => ({
      messages: [...s.messages, userMsg],
      chatLoading: true,
      actionError: null,
    }))

    try {
      const res = await api.sendChat(token, text.trim())
      const assistantMsg: ChatMessage = {
        id: msgId(),
        role: 'assistant',
        kind: res.response_kind,
        content: res.reply,
        restaurants: res.restaurants,
        dishes: res.dishes,
        timestamp: new Date().toISOString(),
      }
      // Always pull authoritative cart state from backend after agent turn
      const freshCart = await api.getCart(token)
      set((s) => ({
        messages: [...s.messages, assistantMsg],
        cart: freshCart,
        pendingPreview: res.pending_confirmation ?? (res.response_kind === 'order_placed' ? null : s.pendingPreview),
        activeOrder: res.order ?? s.activeOrder,
        agentStage: res.agent_stage,
        traces: [...s.traces, ...res.tool_traces],
        lastLatencyMs: res.latency_ms,
        errors: [...s.errors, ...res.errors],
        chatLoading: false,
      }))
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Agent request failed.'
      set((s) => ({
        chatLoading: false,
        actionError: message,
        errors: [...s.errors, message],
        messages: [
          ...s.messages,
          {
            id: msgId(),
            role: 'assistant',
            kind: 'error',
            content: `⚠️ ${message}`,
            timestamp: new Date().toISOString(),
          },
        ],
      }))
    }
  },

  refreshCart: async () => {
    const { token } = get()
    if (!token) return
    try {
      const cart = await api.getCart(token)
      set({ cart })
    } catch (err) {
      set({ actionError: err instanceof Error ? err.message : 'Failed to load cart.' })
    }
  },

  addDishToCart: async (dishId, quantity = 1) => {
    const { token } = get()
    if (!token) return
    set({ actionError: null })
    try {
      const cart = await api.addCartItem(token, dishId, quantity)
      set({ cart, pendingPreview: null })
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Could not add dish to cart.'
      set((s) => ({ actionError: message, errors: [...s.errors, message] }))
    }
  },

  updateItemQty: async (itemId, quantity) => {
    const { token } = get()
    if (!token) return
    set({ actionError: null })
    try {
      const cart = await api.updateCartItem(token, itemId, quantity)
      set({ cart, pendingPreview: null })
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Could not update item.'
      set((s) => ({ actionError: message, errors: [...s.errors, message] }))
    }
  },

  removeItem: async (itemId) => {
    const { token } = get()
    if (!token) return
    set({ actionError: null })
    try {
      const cart = await api.removeCartItem(token, itemId)
      set({ cart, pendingPreview: null })
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Could not remove item.'
      set((s) => ({ actionError: message, errors: [...s.errors, message] }))
    }
  },

  previewCurrentCart: async () => {
    const { token } = get()
    if (!token) return
    set({ loading: true, actionError: null })
    try {
      const preview = await api.previewOrder(token)
      set({ pendingPreview: preview, agentStage: 'preview', loading: false })
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Could not preview order.'
      set((s) => ({ loading: false, actionError: message, errors: [...s.errors, message] }))
    }
  },

  confirmOrder: async (highValueConfirmed) => {
    const { token, pendingPreview } = get()
    if (!token || !pendingPreview) return
    set({ loading: true, actionError: null })
    try {
      const order = await api.placeOrder(token, {
        confirmation_id: pendingPreview.confirmation_id,
        explicit_confirm: true,
        high_value_confirmed: highValueConfirmed,
      })
      const freshCart = await api.getCart(token)
      set((s) => ({
        activeOrder: order,
        pendingPreview: null,
        cart: freshCart,
        agentStage: 'order_placed',
        loading: false,
        messages: [
          ...s.messages,
          {
            id: msgId(),
            role: 'assistant',
            kind: 'order_placed',
            content: `✅ Order **${order.id}** placed at **${order.restaurant_name}**! Status: **${order.status}**, Total: **₹${order.total.toFixed(2)}**, ETA: ~${order.estimated_delivery_minutes} min.`,
            timestamp: new Date().toISOString(),
          },
        ],
      }))
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Order placement failed.'
      set((s) => ({ loading: false, actionError: message, errors: [...s.errors, message] }))
    }
  },

  rejectPreview: () => {
    set({ pendingPreview: null, agentStage: 'cart' })
  },

  refreshOrder: async () => {
    const { token, activeOrder } = get()
    if (!token || !activeOrder) return
    try {
      const order = await api.getOrder(token, activeOrder.id)
      set({ activeOrder: order })
    } catch (err) {
      set({ actionError: err instanceof Error ? err.message : 'Failed to refresh order.' })
    }
  },

  advanceOrder: async () => {
    const { token, activeOrder } = get()
    if (!token || !activeOrder) return
    set({ actionError: null })
    try {
      const order = await api.advanceOrder(token, activeOrder.id)
      set({ activeOrder: order })
    } catch (err) {
      set({ actionError: err instanceof Error ? err.message : 'Cannot advance order.' })
    }
  },

  cancelActiveOrder: async () => {
    const { token, activeOrder } = get()
    if (!token || !activeOrder) return
    set({ actionError: null })
    try {
      const order = await api.cancelOrder(token, activeOrder.id, 'Cancelled from web UI.')
      set({ activeOrder: order })
    } catch (err) {
      set({ actionError: err instanceof Error ? err.message : 'Cannot cancel order.' })
    }
  },

  clearError: () => set({ actionError: null }),
}))
