import { useEffect, useState } from 'react'
import { getComponentHealth } from './services/api'
import Chat from './components/Chat'
import Checklist from './components/Checklist'
import Compare from './components/Compare'
import Debate from './components/Debate'

const TABS = [
  ['ask', 'Ask', Chat],
  ['compare', 'Compare', Compare],
  ['debate', 'Debate', Debate],
  ['checklist', 'Checklist', Checklist],
]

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
  const [tab, setTab] = useState('ask')

  useEffect(() => {
    getComponentHealth().then(setHealth).catch(() => setOffline(true))
  }, [])

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <div className={`mx-auto flex min-h-screen flex-col px-4 ${tab === 'compare' ? 'max-w-6xl' : 'max-w-3xl'}`}>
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
        <nav className="flex flex-wrap gap-1 pt-3" aria-label="Mode">
          {TABS.map(([id, label]) => (
            <button
              key={id}
              type="button"
              aria-current={tab === id ? 'page' : undefined}
              onClick={() => setTab(id)}
              className={`rounded-lg px-4 py-1.5 text-sm font-medium focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 ${
                tab === id ? 'bg-slate-800 text-slate-100' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {label}
            </button>
          ))}
        </nav>
        {/* All stay mounted, so switching tabs never loses a conversation. */}
        {TABS.map(([id, , View]) => (
          <main key={id} hidden={tab !== id} className={tab === id ? 'flex flex-1 flex-col pt-4' : ''}>
            <View />
          </main>
        ))}
        <p className="pb-3 text-center text-xs text-slate-600">
          Educational analysis of published writing, not personalized financial advice.
        </p>
      </div>
    </div>
  )
}
