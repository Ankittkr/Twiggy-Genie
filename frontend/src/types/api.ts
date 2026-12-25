export type DietType = 'veg' | 'jain' | 'eggetarian' | 'nonveg'

export type OrderStatus =
  | 'PLACED'
  | 'ACCEPTED'
  | 'PREPARING'
  | 'OUT_FOR_DELIVERY'
  | 'DELIVERED'
  | 'CANCELLED'

export interface Profile {
  user_id: string
  diet: DietType
  allergens: string[]
  city: string
  budget: number | null
  delivery_latitude: number | null
  delivery_longitude: number | null
  delivery_address: string | null
  created_at: string
  updated_at: string
}

export interface EvalTokenPayload {
  diet: DietType
  allergens: string[]
  city: string
  budget: number | null
  delivery_latitude?: number | null
  delivery_longitude?: number | null
  delivery_address?: string | null
}

export interface Restaurant {
  id: string
  name: string
  city: string
  cuisine: string
  description: string
  lat: number
  lng: number
  rating: number
  open_hours: string
  is_open: boolean
  price_band: number
  description_is_untrusted?: boolean
  estimated_distance_km?: number | null
}

export interface Dish {
  id: string
  restaurant_id: string
  restaurant_name: string | null
  name: string
  veg_type: 'veg' | 'egg' | 'nonveg'
  jain_friendly: boolean
  spice_level: number
  allergens: string[] | null
  price: number
  prep_minutes: number
  rating: number
  allergen_info_missing: boolean
  is_eligible_for_profile: boolean | null
  ineligibility_reasons: string[]
  estimated_eta_minutes: number | null
  eta_is_fallback: boolean | null
}

export interface CartItem {
  id: string
  dish_id: string
  dish_name: string
  restaurant_id: string
  restaurant_name: string
  veg_type: string
  jain_friendly: boolean
  spice_level: number
  allergens: string[] | null
  quantity: number
  unit_price: number
  line_total: number
  prep_minutes: number
  created_at: string
}

export interface Cart {
  cart_id: string
  status: string
  restaurant_id: string | null
  restaurant_name: string | null
  restaurant_is_open: boolean | null
  items: CartItem[]
  item_count: number
  subtotal: number
  delivery_fee: number
  total: number
  budget: number | null
  within_budget: boolean | null
  requires_high_value_confirm: boolean
  cart_hash: string
  warnings: string[]
  updated_at: string
}

export interface OrderPreviewItem {
  dish_id: string
  dish_name: string
  quantity: number
  unit_price: number
  line_total: number
  prep_minutes: number
  veg_type: string
  jain_friendly: boolean
  allergens: string[] | null
}

export interface OrderPreview {
  confirmation_id: string
  cart_id: string
  cart_hash: string
  restaurant_id: string
  restaurant_name: string
  restaurant_is_open: boolean
  items: OrderPreviewItem[]
  subtotal: number
  delivery_fee: number
  total: number
  budget: number | null
  within_budget: boolean | null
  estimated_delivery_minutes: number
  max_prep_minutes: number
  estimated_travel_minutes: number
  distance_km: number | null
  eta_is_fallback: boolean
  eta_note: string
  delivery_address: string | null
  requires_high_value_confirm: boolean
  high_value_threshold: number
  warnings: string[]
  expires_at: string
  summary_text: string
}

export interface OrderItem {
  id: string
  dish_id: string
  dish_name: string
  quantity: number
  unit_price: number
  line_total: number
}

export interface OrderEvent {
  status: OrderStatus
  note: string | null
  created_at: string
}

export interface Order {
  id: string
  restaurant_id: string
  restaurant_name: string
  status: OrderStatus
  subtotal: number
  delivery_fee: number
  total: number
  estimated_delivery_minutes: number
  eta_is_fallback: boolean
  eta_note: string | null
  delivery_address: string | null
  cancel_reason: string | null
  items: OrderItem[]
  events: OrderEvent[]
  next_allowed_status: OrderStatus | null
  can_cancel: boolean
  created_at: string
  updated_at: string
}

export interface ToolTrace {
  tool: string
  node: string
  inputs: Record<string, unknown>
  output: Record<string, unknown>
  ok: boolean
  latency_ms: number
  error: string | null
}

export interface AgentChatResponse {
  reply: string
  response_kind: string
  agent_stage: string
  intent: string | null
  restaurants: Restaurant[]
  dishes: Dish[]
  cart: Cart | null
  pending_confirmation: OrderPreview | null
  order: Order | null
  order_id: string | null
  errors: string[]
  tool_traces: ToolTrace[]
  latency_ms: number
  llm_usage: {
    provider?: string
    model?: string
    input_tokens?: number
    output_tokens?: number
    estimated_cost_usd?: number
    used_llm?: boolean
  }
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  kind?: string
  restaurants?: Restaurant[]
  dishes?: Dish[]
  timestamp: string
}
