import { useCallback, useEffect, useState } from 'react'
import { getComponentHealth, getPersonas } from './services/api'
import { enterDemo, isDemo, leaveDemo } from './demo/demoMode'
import Chat from './components/Chat'
import Checklist from './components/Checklist'
import Compare from './components/Compare'
import Debate from './components/Debate'
import Portfolio from './components/Portfolio'

const PAGES = [
  ['ask', 'Ask', Chat],
  ['compare', 'Compare', Compare],
  ['debate', 'Debate', Debate],
  ['checklist', 'Checklist', Checklist],
  ['portfolio', 'Portfolio', Portfolio],
]

// Only says something when a part isn't working, and what that means for the user.
function problem(health) {
  if (!health) return ''
  if (!health.llm_configured) return 'The answer service has no API key, so only Checklist and Portfolio will work.'
  if (health.chroma !== 'up') return "The library of texts isn't loading, so nothing can be looked up right now."
  if (health.mongo !== 'up') return "Past chats aren't available right now. Everything else works."
  return ''
}

const tourModule = () => import('./demo/tour')
const stopTour = () => tourModule().then((m) => m.stopTour())

function DemoBar({ onTour, onLeave }) {
  const [date, setDate] = useState('')
  useEffect(() => {
    import('./demo/demoApi').then((m) =>
      setDate(new Date(m.recorded).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })),
    )
  }, [])
  return (
    <div className="demo-bar flex flex-wrap items-center justify-between gap-x-6 gap-y-1 bg-ink px-4 py-2.5 text-sm text-white sm:px-10">
      <p>This is the demo: real answers and prices{date && `, saved on ${date}`}.</p>
      <div className="flex gap-5">
        <button type="button" className="py-1 font-semibold underline underline-offset-4 focus-visible:outline-marker" onClick={onTour}>
          Restart the tour
        </button>
        <button type="button" className="py-1 font-semibold underline underline-offset-4 focus-visible:outline-marker" onClick={onLeave}>
          Leave the demo
        </button>
      </div>
    </div>
  )
}

function Workspace({ demo, onEnter, onLeave }) {
  const [page, setPage] = useState('ask')
  const [runs, setRuns] = useState({}) // page -> something to start there; a new object starts it again
  const [personas, setPersonas] = useState([])
  const [notice, setNotice] = useState('')
  const [offline, setOffline] = useState(false)

  const go = useCallback((to, run) => {
    setPage(to)
    if (run) setRuns((all) => ({ ...all, [to]: { ...run } }))
  }, [])

  useEffect(() => {
    getPersonas().then(setPersonas).catch(() => setOffline(true))
    if (!demo) getComponentHealth().then((h) => setNotice(problem(h))).catch(() => setOffline(true))
  }, [demo])

  const startTour = useCallback(() => tourModule().then((m) => m.startTour(go)), [go])
  useEffect(() => {
    if (!demo || !personas.length) return
    startTour()
    return () => void stopTour()
  }, [demo, personas.length, startTour])

  return (
    <div className="flex min-h-screen flex-col">
      {demo && <DemoBar onTour={startTour} onLeave={onLeave} />}
      <div className="mx-auto flex w-full max-w-[1180px] flex-1 flex-col">
        <header className="flex flex-wrap items-center justify-between gap-x-10 px-4 pt-3 sm:px-10">
          <h1 className="py-2 font-book text-lg font-bold">Oracle Finance</h1>
          {!demo && (
            <button type="button" className="link py-2 text-sm font-semibold sm:order-last" onClick={onEnter}>
              Take the demo tour
            </button>
          )}
          <nav aria-label="Pages" className="flex w-full flex-wrap gap-x-4 text-[0.94rem] sm:w-auto sm:flex-1 sm:gap-x-7 sm:text-base">
            {PAGES.map(([id, label]) => (
              <button key={id} type="button" className="tab" aria-current={page === id ? 'page' : undefined} onClick={() => setPage(id)}>
                {label}
              </button>
            ))}
          </nav>
        </header>
        {offline && (
          <p role="alert" className="mx-4 mt-3 rounded-[3px] bg-[#f6ecd2] px-4 py-3 sm:mx-10">
            Can&apos;t reach the backend, so questions won&apos;t work yet. Start it on port 8000, or{' '}
            <button type="button" className="link font-semibold" onClick={onEnter}>
              look around in the demo
            </button>
            .
          </p>
        )}
        {!offline && notice && <p role="status" className="mx-4 mt-3 rounded-[3px] bg-[#f6ecd2] px-4 py-3 sm:mx-10">{notice}</p>}
        {/* All stay mounted, so changing page never loses a conversation. */}
        {PAGES.map(([id, , View]) => (
          <main key={id} hidden={page !== id} className={page === id ? 'flex flex-1 flex-col' : ''}>
            <View personas={personas} run={runs[id]} openChecklist={(company, persona) => go('checklist', { company, persona })} />
          </main>
        ))}
        <footer className="bg-sheet px-4 pb-5 pt-2 text-sm text-soft sm:px-10">
          For learning from published writing. It is not financial advice.
        </footer>
      </div>
    </div>
  )
}

export default function App() {
  const [demo, setDemo] = useState(isDemo)
  const change = (on) => {
    if (on) enterDemo()
    else leaveDemo()
    setDemo(on)
    window.scrollTo(0, 0)
  }
  // The key gives each mode a clean start.
  return <Workspace key={demo ? 'demo' : 'live'} demo={demo} onEnter={() => change(true)} onLeave={() => change(false)} />
}
