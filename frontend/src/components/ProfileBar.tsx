import { useState } from 'react'
import { MapPin, RefreshCw, ShieldCheck, UserCircle2, Wallet } from 'lucide-react'
import { useGenieStore } from '../store/useGenieStore'
import type { DietType } from '../types/api'

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']
const ALLERGENS = ['peanut', 'tree_nut', 'dairy', 'gluten', 'soy', 'egg', 'shellfish']
const DIETS: { value: DietType; label: string }[] = [
  { value: 'veg', label: 'Vegetarian' },
  { value: 'jain', label: 'Jain' },
  { value: 'eggetarian', label: 'Eggetarian' },
  { value: 'nonveg', label: 'Non-Veg' },
]

export function ProfileBar() {
  const { profile, loading, initSession } = useGenieStore()
  const [open, setOpen] = useState(!profile)
  const [diet, setDiet] = useState<DietType>(profile?.diet ?? 'veg')
  const [city, setCity] = useState(profile?.city ?? 'Bengaluru')
  const [budget, setBudget] = useState(profile?.budget?.toString() ?? '500')
  const [selectedAllergens, setSelectedAllergens] = useState<string[]>(profile?.allergens ?? ['peanut'])

  const toggleAllergen = (a: string) => {
    setSelectedAllergens((prev) =>
      prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a],
    )
  }

  const handleStart = async (e: React.FormEvent) => {
    e.preventDefault()
    await initSession({
      diet,
      city,
      allergens: selectedAllergens,
      budget: budget.trim() ? Number(budget) : null,
    })
    setOpen(false)
  }

  return (
    <header className="sticky top-0 z-20 border-b border-stone-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-orange-500 to-amber-500 text-lg font-bold text-white shadow-sm">
            G
          </div>
          <div>
            <h1 className="text-base font-bold leading-tight text-stone-900">Twiggy Genie</h1>
            <p className="text-xs text-stone-500">AI food ordering with backend guardrails &amp; MCP</p>
          </div>
        </div>

        {profile && (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 font-medium text-emerald-700 ring-1 ring-emerald-200">
              <ShieldCheck className="h-3.5 w-3.5" />
              {profile.diet.toUpperCase()}
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-stone-100 px-2.5 py-1 font-medium text-stone-700">
              <MapPin className="h-3.5 w-3.5" />
              {profile.city}
            </span>
            {profile.budget !== null && (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-1 font-medium text-amber-800 ring-1 ring-amber-200">
                <Wallet className="h-3.5 w-3.5" />₹{profile.budget}
              </span>
            )}
            {profile.allergens.length > 0 && (
              <span className="rounded-full bg-rose-50 px-2.5 py-1 font-medium text-rose-700 ring-1 ring-rose-200">
                No {profile.allergens.join(', ')}
              </span>
            )}
            <button
              type="button"
              onClick={() => setOpen((v) => !v)}
              className="inline-flex items-center gap-1 rounded-lg border border-stone-300 bg-white px-2.5 py-1 font-medium text-stone-700 transition hover:bg-stone-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              New Profile
            </button>
          </div>
        )}
      </div>

      {open && (
        <form
          onSubmit={handleStart}
          className="border-t border-stone-200 bg-orange-50/50 px-4 py-3"
        >
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-end gap-4">
            <div>
              <label className="mb-1 block text-xs font-medium text-stone-700">Diet</label>
              <select
                value={diet}
                onChange={(e) => setDiet(e.target.value as DietType)}
                className="rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm shadow-xs focus:border-orange-500 focus:outline-none"
              >
                {DIETS.map((d) => (
                  <option key={d.value} value={d.value}>
                    {d.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-stone-700">City</label>
              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm shadow-xs focus:border-orange-500 focus:outline-none"
              >
                {CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-stone-700">Budget (₹)</label>
              <input
                type="number"
                min={0}
                step={50}
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                placeholder="Optional"
                className="w-28 rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm shadow-xs focus:border-orange-500 focus:outline-none"
              />
            </div>

            <div className="flex-1 min-w-[240px]">
              <label className="mb-1 block text-xs font-medium text-stone-700">Allergens to avoid</label>
              <div className="flex flex-wrap gap-1.5">
                {ALLERGENS.map((a) => {
                  const active = selectedAllergens.includes(a)
                  return (
                    <button
                      key={a}
                      type="button"
                      onClick={() => toggleAllergen(a)}
                      className={`rounded-full px-2.5 py-1 text-xs font-medium transition ${
                        active
                          ? 'bg-rose-600 text-white shadow-xs'
                          : 'border border-stone-300 bg-white text-stone-600 hover:bg-stone-50'
                      }`}
                    >
                      {a}
                    </button>
                  )
                })}
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-lg bg-orange-600 px-4 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-orange-700 disabled:opacity-50"
            >
              <UserCircle2 className="h-4 w-4" />
              {loading ? 'Starting…' : profile ? 'Start Fresh Session' : 'Create Profile & Start'}
            </button>
          </div>
        </form>
      )}
    </header>
  )
}
