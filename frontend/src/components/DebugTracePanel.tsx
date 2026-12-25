import { useState } from 'react'
import { Bug, ChevronDown, ChevronUp, Clock } from 'lucide-react'
import { useGenieStore } from '../store/useGenieStore'

export function DebugTracePanel() {
  const { agentStage, traces, lastLatencyMs, errors } = useGenieStore()
  const [open, setOpen] = useState(true)

  return (
    <section className="rounded-2xl border border-stone-200 bg-stone-950 text-stone-100 shadow-xs">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-3 text-left text-xs font-semibold"
      >
        <span className="flex items-center gap-2">
          <Bug className="h-4 w-4 text-amber-400" />
          Developer Trace (Secrets Redacted)
        </span>
        <span className="flex items-center gap-2 text-stone-400">
          {lastLatencyMs !== null && (
            <span className="inline-flex items-center gap-1">
              <Clock className="h-3 w-3" />
              {lastLatencyMs.toFixed(0)}ms
            </span>
          )}
          <span className="rounded bg-stone-800 px-2 py-0.5 text-[10px] uppercase text-amber-300">
            {agentStage}
          </span>
          {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </span>
      </button>

      {open && (
        <div className="max-h-80 space-y-2 overflow-y-auto border-t border-stone-800 p-3 text-[11px]">
          {errors.length > 0 && (
            <div className="rounded-lg border border-rose-800 bg-rose-950/60 p-2 text-rose-200">
              <p className="font-semibold">Recent Errors ({errors.length})</p>
              <p className="mt-0.5">{errors[errors.length - 1]}</p>
            </div>
          )}

          {traces.length === 0 ? (
            <p className="text-stone-500">No MCP tool calls recorded yet.</p>
          ) : (
            [...traces].reverse().map((tr, i) => (
              <div key={i} className="rounded-lg border border-stone-800 bg-stone-900 p-2.5">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-semibold text-orange-300">{tr.tool}</span>
                  <span className="flex items-center gap-2">
                    <span className="text-stone-400">{tr.latency_ms.toFixed(1)}ms</span>
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                        tr.ok ? 'bg-emerald-900 text-emerald-300' : 'bg-rose-900 text-rose-300'
                      }`}
                    >
                      {tr.ok ? 'OK' : 'ERR'}
                    </span>
                  </span>
                </div>
                <p className="mt-1 text-[10px] text-stone-400">node: {tr.node}</p>
                <pre className="mt-1 overflow-x-auto rounded bg-stone-950 p-1.5 text-[10px] text-stone-300">
                  {JSON.stringify({ inputs: tr.inputs, ok: tr.ok, error: tr.error }, null, 2)}
                </pre>
              </div>
            ))
          )}
        </div>
      )}
    </section>
  )
}
