import { X } from 'lucide-react'
import { CartPanel } from './components/CartPanel'
import { ChatPanel } from './components/ChatPanel'
import { DebugTracePanel } from './components/DebugTracePanel'
import { OrderPreviewCard } from './components/OrderPreviewCard'
import { ProfileBar } from './components/ProfileBar'
import { TrackingPanel } from './components/TrackingPanel'
import { useGenieStore } from './store/useGenieStore'

export function App() {
  const { actionError, clearError } = useGenieStore()

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      <ProfileBar />

      {actionError && (
        <div className="mx-auto mt-3 max-w-[1440px] px-4">
          <div className="flex items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs font-medium text-rose-800">
            <span>{actionError}</span>
            <button
              type="button"
              onClick={clearError}
              className="rounded p-0.5 hover:bg-rose-100"
              aria-label="Dismiss error"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      <main className="mx-auto grid max-w-[1440px] gap-4 p-4 lg:grid-cols-[1fr_400px]">
        <ChatPanel />
        <aside className="space-y-4">
          <OrderPreviewCard />
          <CartPanel />
          <TrackingPanel />
          <DebugTracePanel />
        </aside>
      </main>
    </div>
  )
}

export default App
