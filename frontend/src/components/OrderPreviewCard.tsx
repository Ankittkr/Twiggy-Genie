import { useState } from 'react'
import { AlertTriangle, CheckCircle2, Clock, ShieldAlert, XCircle } from 'lucide-react'
import { useGenieStore } from '../store/useGenieStore'

export function OrderPreviewCard() {
  const { pendingPreview, loading, confirmOrder, rejectPreview } = useGenieStore()
  const [highValueAck, setHighValueAck] = useState(false)

  if (!pendingPreview) return null

  const needsExtra = pendingPreview.requires_high_value_confirm
  const canConfirm = !needsExtra || highValueAck

  return (
    <section className="rounded-2xl border-2 border-orange-400 bg-orange-50/40 p-4 shadow-sm">
      <div className="mb-2 flex items-center justify-between">
        <h2 className="text-sm font-bold text-stone-900">Order Preview — Confirmation Required</h2>
        <span className="rounded-full bg-orange-100 px-2 py-0.5 text-[11px] font-semibold text-orange-800">
          {pendingPreview.restaurant_name}
        </span>
      </div>

      <ul className="space-y-1 rounded-xl bg-white p-3 text-xs text-stone-700">
        {pendingPreview.items.map((it) => (
          <li key={it.dish_id} className="flex justify-between">
            <span>
              {it.quantity}× {it.dish_name}
            </span>
            <span className="font-medium">₹{it.line_total.toFixed(2)}</span>
          </li>
        ))}
        <li className="flex justify-between border-t border-stone-100 pt-1.5 text-stone-500">
          <span>Subtotal + Delivery Fee</span>
          <span>
            ₹{pendingPreview.subtotal.toFixed(2)} + ₹{pendingPreview.delivery_fee.toFixed(2)}
          </span>
        </li>
        <li className="flex justify-between text-sm font-bold text-stone-900">
          <span>Total</span>
          <span>₹{pendingPreview.total.toFixed(2)}</span>
        </li>
      </ul>

      <div className="mt-2.5 flex items-start gap-2 rounded-lg bg-white px-3 py-2 text-xs text-stone-700">
        <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-orange-600" />
        <div>
          <p className="font-semibold">
            Estimated delivery: ~{pendingPreview.estimated_delivery_minutes} min
            {pendingPreview.eta_is_fallback ? ' (fallback estimate)' : ''}
          </p>
          <p className="text-[11px] text-stone-500">{pendingPreview.eta_note}</p>
        </div>
      </div>

      {pendingPreview.warnings.length > 0 && (
        <div className="mt-2.5 space-y-1 rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
          {pendingPreview.warnings.map((w, i) => (
            <div key={i} className="flex items-start gap-1.5">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      {needsExtra && (
        <label className="mt-3 flex cursor-pointer items-start gap-2 rounded-xl border border-rose-300 bg-rose-50 p-2.5 text-xs text-rose-900">
          <input
            type="checkbox"
            checked={highValueAck}
            onChange={(e) => setHighValueAck(e.target.checked)}
            className="mt-0.5 h-4 w-4 accent-rose-600"
          />
          <span className="flex items-start gap-1">
            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-600" />
            <span>
              I explicitly confirm this high-value order of{' '}
              <strong>₹{pendingPreview.total.toFixed(2)}</strong> (above ₹
              {pendingPreview.high_value_threshold.toFixed(0)}).
            </span>
          </span>
        </label>
      )}

      <div className="mt-3 flex gap-2">
        <button
          type="button"
          disabled={loading || !canConfirm}
          onClick={() => {
            void confirmOrder(needsExtra ? highValueAck : false)
            setHighValueAck(false)
          }}
          className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-emerald-700 disabled:opacity-40"
        >
          <CheckCircle2 className="h-4 w-4" />
          {needsExtra ? 'Confirm High-Value Order' : 'Confirm & Place Order'}
        </button>
        <button
          type="button"
          disabled={loading}
          onClick={rejectPreview}
          className="inline-flex items-center justify-center gap-1 rounded-xl border border-stone-300 bg-white px-3 py-2 text-xs font-semibold text-stone-700 transition hover:bg-stone-50"
        >
          <XCircle className="h-4 w-4" />
          Reject
        </button>
      </div>
    </section>
  )
}
