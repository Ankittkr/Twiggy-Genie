import { Check, FastForward, Package, RefreshCw, XCircle } from 'lucide-react'
import { useGenieStore } from '../store/useGenieStore'
import type { OrderStatus } from '../types/api'

const STEPS: OrderStatus[] = [
  'PLACED',
  'ACCEPTED',
  'PREPARING',
  'OUT_FOR_DELIVERY',
  'DELIVERED',
]

export function TrackingPanel() {
  const { activeOrder, refreshOrder, advanceOrder, cancelActiveOrder } = useGenieStore()

  if (!activeOrder) return null

  const currentIdx = STEPS.indexOf(activeOrder.status)
  const isCancelled = activeOrder.status === 'CANCELLED'

  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4 shadow-xs">
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Package className="h-4 w-4 text-orange-600" />
          <div>
            <h2 className="text-sm font-semibold text-stone-900">Order Tracking</h2>
            <p className="font-mono text-[11px] text-stone-500">{activeOrder.id}</p>
          </div>
        </div>
        <span
          className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
            isCancelled
              ? 'bg-rose-100 text-rose-700'
              : activeOrder.status === 'DELIVERED'
                ? 'bg-emerald-100 text-emerald-700'
                : 'bg-orange-100 text-orange-700'
          }`}
        >
          {activeOrder.status}
        </span>
      </div>

      <p className="mb-3 text-xs text-stone-600">
        {activeOrder.restaurant_name} · ₹{activeOrder.total.toFixed(2)} · ETA ~
        {activeOrder.estimated_delivery_minutes} min
      </p>

      {!isCancelled && (
        <ol className="mb-3 space-y-2">
          {STEPS.map((step, idx) => {
            const done = currentIdx >= idx
            return (
              <li key={step} className="flex items-center gap-2.5 text-xs">
                <span
                  className={`flex h-5 w-5 items-center justify-center rounded-full border ${
                    done
                      ? 'border-emerald-600 bg-emerald-600 text-white'
                      : 'border-stone-300 bg-white text-transparent'
                  }`}
                >
                  <Check className="h-3 w-3" />
                </span>
                <span className={done ? 'font-semibold text-stone-900' : 'text-stone-400'}>
                  {step.replace(/_/g, ' ')}
                </span>
              </li>
            )
          })}
        </ol>
      )}

      {isCancelled && activeOrder.cancel_reason && (
        <p className="mb-3 rounded-lg bg-rose-50 p-2 text-xs text-rose-700">
          Cancelled: {activeOrder.cancel_reason}
        </p>
      )}

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => void refreshOrder()}
          className="inline-flex items-center gap-1 rounded-lg border border-stone-300 bg-white px-2.5 py-1.5 text-xs font-medium text-stone-700 hover:bg-stone-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
        {activeOrder.next_allowed_status && (
          <button
            type="button"
            onClick={() => void advanceOrder()}
            className="inline-flex items-center gap-1 rounded-lg bg-stone-900 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-stone-800"
          >
            <FastForward className="h-3.5 w-3.5" />
            Simulate {activeOrder.next_allowed_status.replace(/_/g, ' ')}
          </button>
        )}
        {activeOrder.can_cancel && (
          <button
            type="button"
            onClick={() => void cancelActiveOrder()}
            className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100"
          >
            <XCircle className="h-3.5 w-3.5" />
            Cancel Order
          </button>
        )}
      </div>
    </section>
  )
}
