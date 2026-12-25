import { AlertTriangle, Minus, Plus, ShoppingCart, Trash2 } from 'lucide-react'
import { useGenieStore } from '../store/useGenieStore'

export function CartPanel() {
  const { cart, loading, updateItemQty, removeItem, previewCurrentCart } = useGenieStore()

  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4 shadow-xs">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ShoppingCart className="h-4 w-4 text-orange-600" />
          <h2 className="text-sm font-semibold text-stone-900">Your Cart</h2>
        </div>
        {cart && cart.item_count > 0 && (
          <span className="rounded-full bg-orange-100 px-2 py-0.5 text-xs font-semibold text-orange-700">
            {cart.item_count} item{cart.item_count > 1 ? 's' : ''}
          </span>
        )}
      </div>

      {!cart || cart.items.length === 0 ? (
        <p className="rounded-xl bg-stone-50 p-4 text-center text-xs text-stone-500">
          Your cart is empty. Search and add dishes to get started.
        </p>
      ) : (
        <div className="space-y-3">
          {cart.restaurant_name && (
            <div className="flex items-center justify-between text-xs text-stone-600">
              <span className="font-medium text-stone-800">{cart.restaurant_name}</span>
              <span
                className={
                  cart.restaurant_is_open ? 'text-emerald-600 font-medium' : 'text-rose-600 font-medium'
                }
              >
                {cart.restaurant_is_open ? 'Open' : 'Closed'}
              </span>
            </div>
          )}

          <ul className="divide-y divide-stone-100">
            {cart.items.map((item) => (
              <li key={item.id} className="flex items-center justify-between gap-2 py-2 text-sm">
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium text-stone-900">{item.dish_name}</p>
                  <p className="text-xs text-stone-500">
                    ₹{item.unit_price.toFixed(2)} each · {item.prep_minutes}m prep
                  </p>
                </div>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    aria-label="Decrease quantity"
                    onClick={() => void updateItemQty(item.id, item.quantity - 1)}
                    className="flex h-6 w-6 items-center justify-center rounded-md border border-stone-300 text-stone-600 hover:bg-stone-100"
                  >
                    <Minus className="h-3 w-3" />
                  </button>
                  <span className="w-5 text-center text-xs font-semibold">{item.quantity}</span>
                  <button
                    type="button"
                    aria-label="Increase quantity"
                    onClick={() => void updateItemQty(item.id, item.quantity + 1)}
                    className="flex h-6 w-6 items-center justify-center rounded-md border border-stone-300 text-stone-600 hover:bg-stone-100"
                  >
                    <Plus className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    aria-label="Remove item"
                    onClick={() => void removeItem(item.id)}
                    className="ml-1 rounded-md p-1 text-stone-400 hover:bg-rose-50 hover:text-rose-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </li>
            ))}
          </ul>

          {cart.warnings.length > 0 && (
            <div className="space-y-1 rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
              {cart.warnings.map((w, idx) => (
                <div key={idx} className="flex items-start gap-1.5">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}

          <div className="space-y-1 border-t border-stone-100 pt-2 text-xs text-stone-600">
            <div className="flex justify-between">
              <span>Subtotal</span>
              <span>₹{cart.subtotal.toFixed(2)}</span>
            </div>
            <div className="flex justify-between">
              <span>Delivery fee</span>
              <span>₹{cart.delivery_fee.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-sm font-bold text-stone-900">
              <span>Total</span>
              <span>₹{cart.total.toFixed(2)}</span>
            </div>
          </div>

          <button
            type="button"
            disabled={loading}
            onClick={() => void previewCurrentCart()}
            className="w-full rounded-xl bg-stone-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-stone-800 disabled:opacity-50"
          >
            Preview Order &amp; ETA
          </button>
        </div>
      )}
    </section>
  )
}
