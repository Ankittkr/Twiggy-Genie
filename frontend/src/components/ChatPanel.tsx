import { useEffect, useRef, useState } from 'react'
import { Flame, Loader2, Plus, Send, Sparkles, Star } from 'lucide-react'
import { useGenieStore } from '../store/useGenieStore'
import type { Dish } from '../types/api'

const SUGGESTIONS = [
  'Find vegetarian food under ₹300',
  'Make it spicy',
  'Show me options without peanuts',
  'Add two of those',
  'Preview the order',
  'Where is my order?',
]

function renderFormattedText(text: string) {
  return text.split('\n').map((line, i) => {
    const parts = line.split(/(\*\*.*?\*\*|`.*?`)/g)
    return (
      <p key={i} className={line.trim() === '' ? 'h-2' : 'leading-relaxed'}>
        {parts.map((part, j) => {
          if (part.startsWith('**') && part.endsWith('**')) {
            return <strong key={j}>{part.slice(2, -2)}</strong>
          }
          if (part.startsWith('`') && part.endsWith('`')) {
            return (
              <code
                key={j}
                className="rounded bg-stone-100 px-1 py-0.5 font-mono text-[11px] text-stone-800"
              >
                {part.slice(1, -1)}
              </code>
            )
          }
          return <span key={j}>{part}</span>
        })}
      </p>
    )
  })
}

function DishCard({ dish, onAdd }: { dish: Dish; onAdd: (id: string) => void }) {
  const vegColor =
    dish.veg_type === 'veg'
      ? 'border-emerald-600 text-emerald-700 bg-emerald-50'
      : dish.veg_type === 'egg'
        ? 'border-amber-500 text-amber-700 bg-amber-50'
        : 'border-rose-600 text-rose-700 bg-rose-50'

  return (
    <div className="flex flex-col justify-between rounded-xl border border-stone-200 bg-white p-3 shadow-xs transition hover:border-orange-300">
      <div>
        <div className="flex items-start justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-1.5">
              <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${vegColor}`}>
                {dish.veg_type}
              </span>
              {dish.jain_friendly && (
                <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                  JAIN
                </span>
              )}
              <span className="inline-flex items-center gap-0.5 text-[11px] text-stone-600">
                <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
                {dish.rating.toFixed(1)}
              </span>
            </div>
            <h4 className="mt-1 text-sm font-semibold text-stone-900">{dish.name}</h4>
            <p className="text-xs text-stone-500">
              {dish.restaurant_name ?? dish.restaurant_id} · {dish.id}
            </p>
          </div>
          <span className="text-sm font-bold text-stone-900">₹{dish.price.toFixed(0)}</span>
        </div>

        <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-stone-500">
          <span className="inline-flex items-center gap-0.5">
            <Flame className="h-3 w-3 text-orange-500" />
            Spice {dish.spice_level}/5
          </span>
          <span>
            {dish.estimated_eta_minutes
              ? `~${dish.estimated_eta_minutes}m${dish.eta_is_fallback ? ' est.' : ''}`
              : `${dish.prep_minutes}m prep`}
          </span>
          {dish.allergens && dish.allergens.length > 0 && (
            <span className="text-rose-600">Contains: {dish.allergens.join(', ')}</span>
          )}
        </div>
      </div>

      <button
        type="button"
        onClick={() => onAdd(dish.id)}
        className="mt-2.5 inline-flex w-full items-center justify-center gap-1 rounded-lg bg-orange-50 px-3 py-1.5 text-xs font-semibold text-orange-700 ring-1 ring-orange-200 transition hover:bg-orange-600 hover:text-white"
      >
        <Plus className="h-3.5 w-3.5" />
        Add to Cart
      </button>
    </div>
  )
}

export function ChatPanel() {
  const { token, messages, chatLoading, sendMessage, addDishToCart } = useGenieStore()
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, chatLoading])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || chatLoading || !token) return
    const text = input
    setInput('')
    await sendMessage(text)
  }

  return (
    <section className="flex h-[calc(100vh-140px)] min-h-[520px] flex-col overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-xs">
      <div className="flex items-center justify-between border-b border-stone-100 px-4 py-3">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-orange-500" />
          <h2 className="text-sm font-semibold text-stone-900">Genie Assistant</h2>
        </div>
        <span className="text-xs text-stone-400">Multi-turn MCP agent</span>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {!token && (
          <div className="rounded-xl border border-dashed border-stone-300 bg-stone-50 p-6 text-center text-sm text-stone-600">
            Create an evaluation profile in the top bar to start chatting with Twiggy Genie.
          </div>
        )}

        {messages.map((m) => (
          <div key={m.id} className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}>
            <div
              className={`max-w-[92%] rounded-2xl px-4 py-2.5 text-sm shadow-xs ${
                m.role === 'user'
                  ? 'bg-orange-600 text-white'
                  : m.kind === 'error'
                    ? 'border border-rose-200 bg-rose-50 text-rose-900'
                    : m.kind === 'clarification'
                      ? 'border border-amber-200 bg-amber-50 text-stone-900'
                      : 'border border-stone-200 bg-stone-50 text-stone-800'
              }`}
            >
              {renderFormattedText(m.content)}
            </div>

            {m.role === 'assistant' && m.dishes && m.dishes.length > 0 && (
              <div className="mt-2 grid w-full gap-2 sm:grid-cols-2">
                {m.dishes.slice(0, 6).map((d) => (
                  <DishCard key={d.id} dish={d} onAdd={(id) => void addDishToCart(id, 1)} />
                ))}
              </div>
            )}
          </div>
        ))}

        {chatLoading && (
          <div className="flex items-center gap-2 text-xs text-stone-500">
            <Loader2 className="h-4 w-4 animate-spin text-orange-500" />
            Genie is checking restaurants &amp; guardrails…
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="border-t border-stone-100 bg-stone-50/70 p-3">
        <div className="mb-2 flex gap-1.5 overflow-x-auto pb-1">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              type="button"
              disabled={!token || chatLoading}
              onClick={() => void sendMessage(s)}
              className="whitespace-nowrap rounded-full border border-stone-200 bg-white px-2.5 py-1 text-xs text-stone-600 transition hover:border-orange-300 hover:text-orange-700 disabled:opacity-40"
            >
              {s}
            </button>
          ))}
        </div>

        <form onSubmit={submit} className="flex gap-2">
          <input
            type="text"
            value={input}
            disabled={!token || chatLoading}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              token ? 'Ask for spicy veg under ₹300, add to cart, preview…' : 'Create a profile first…'
            }
            className="flex-1 rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-sm shadow-xs focus:border-orange-500 focus:outline-none disabled:bg-stone-100"
          />
          <button
            type="submit"
            disabled={!token || chatLoading || !input.trim()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-orange-600 px-4 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-orange-700 disabled:opacity-40"
          >
            <Send className="h-4 w-4" />
            Send
          </button>
        </form>
      </div>
    </section>
  )
}
