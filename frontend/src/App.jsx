import { useEffect, useState } from 'react'
import { getComponentHealth } from './services/api'
import Chat from './components/Chat'

function Dot({ label, ok }) {
  return (
    <span className="flex items-center gap-1.5 text-xs text-slate-400" title={`${label}: ${ok ? 'up' : 'down'}`}>
      <span className={`h-2 w-2 rounded-full ${ok ? 'bg-emerald-400' : 'bg-rose-400'}`} />
      {label}
    </span>
  )
}

export default function App() {
  const [health, setHealth] = useState(null)
  const [offline, setOffline] = useState(false)

  useEffect(() => {
    getComponentHealth().then(setHealth).catch(() => setOffline(true))
  }, [])

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto flex min-h-screen max-w-3xl flex-col px-4">
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 py-4">
          <h1 className="text-xl font-bold tracking-tight">
            Oracle <span className="text-emerald-400">Finance</span>
          </h1>
          <div className="flex gap-3">
            {offline && <span className="text-xs text-rose-400">Backend unreachable (is uvicorn on :8000?)</span>}
            {health && (
              <>
                <Dot label="Mongo" ok={health.mongo === 'up'} />
                <Dot label="Chroma" ok={health.chroma === 'up'} />
                <Dot label="LLM" ok={health.llm_configured} />
              </>
            )}
          </div>
        </header>
        <main className="flex flex-1 flex-col pt-4">
          <Chat />
        </main>
        <p className="pb-3 text-center text-xs text-slate-600">
          Educational analysis of published writing, not personalized financial advice.
        </p>
      </div>
    </div>
  )
}
