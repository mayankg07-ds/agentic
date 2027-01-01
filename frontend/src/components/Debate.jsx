import { useEffect, useState } from 'react'
import { getPersonas, streamDebate } from '../services/api'
import AnswerCard from './AnswerCard'
import { ErrorNote } from './Message'
import { FinishedTrace, LiveTrace } from './Trace'

const EXAMPLES = [
  ['Should investors try to time the market cycle?', 'buffett', 'marks'],
  ["Is Coca-Cola a good buy at today's price?", 'buffett', 'lynch'],
  ['Is it better to own a few great companies or to diversify widely?', 'ackman', 'dalio'],
]

const ROUNDS = [
  ['opening', 'Opening cases'],
  ['rebuttal', 'Rebuttals'],
]

// Both sides work at once, so what comes next depends on how many turns are in.
function working(steps, turns) {
  if (!steps.length) return "Searching both investors' writings…"
  if (turns.length < 2) return 'Writing the opening cases…'
  return turns.length < 4 && !turns.some((t) => t.refused) ? 'Writing the rebuttals…' : 'Summing up…'
}

function Side({ label, value, other, personas, onChange, disabled }) {
  return (
    <label className="flex min-w-0 flex-1 flex-col gap-1 text-xs text-slate-500">
      {label}
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2.5 text-sm text-slate-100 focus:border-emerald-500 focus:outline-none"
      >
        {personas.map((p) => (
          <option key={p.id} value={p.id} disabled={!p.available || p.id === other}>
            {p.name}
            {!p.available && ' (books not added yet)'}
          </option>
        ))}
      </select>
    </label>
  )
}

export default function Debate() {
  const [personas, setPersonas] = useState([])
  const [a, setA] = useState('buffett')
  const [b, setB] = useState('marks')
  const [input, setInput] = useState('')
  const [topic, setTopic] = useState('')
  const [busy, setBusy] = useState(false)
  const [steps, setSteps] = useState([])
  const [turns, setTurns] = useState([])
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    getPersonas()
      .then(setPersonas)
      .catch(() => setError("Can't load the investors. Is the backend running?"))
  }, [])

  const start = async (text, left = a, right = b) => {
    const q = text.trim()
    if (!q || busy) return
    setInput(q)
    setTopic(q)
    setA(left)
    setB(right)
    setSteps([])
    setTurns([])
    setResult(null)
    setError('')
    setBusy(true)
    try {
      const data = await streamDebate(q, left, right, {
        onStep: (s) => setSteps((all) => [...all, s]),
        onTurn: (t) => setTurns((all) => [...all, t]),
      })
      setTurns(data.transcript)
      setResult(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const ready = (id) => personas.some((p) => p.id === id && p.available)
  const examples = EXAMPLES.filter(([, x, y]) => ready(x) && ready(y))

  return (
    <div className="flex flex-1 flex-col pb-6">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          start(input)
        }}
        className="space-y-3 border-b border-slate-800 pb-4"
      >
        <div className="flex items-end gap-3">
          <Side label="First investor" value={a} other={b} personas={personas} onChange={setA} disabled={busy} />
          <span className="pb-2.5 text-sm text-slate-500">vs</span>
          <Side label="Second investor" value={b} other={a} personas={personas} onChange={setB} disabled={busy} />
        </div>
        <div className="flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="What should they debate?"
            maxLength={500}
            disabled={busy}
            aria-label="Debate question"
            className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={busy || !input.trim() || !ready(a) || !ready(b)}
            className="shrink-0 rounded-lg bg-emerald-500 px-5 py-2.5 font-medium text-slate-950 hover:bg-emerald-400 disabled:opacity-40"
          >
            Debate
          </button>
        </div>
        <p className="text-xs text-slate-500">
          Each side argues only from that investor&apos;s own writings. These are not their actual words.
        </p>
      </form>

      {!topic && examples.length > 0 && (
        <div className="pt-4">
          <p className="mb-3 text-sm text-slate-400">Try a debate:</p>
          <div className="flex flex-col gap-2">
            {examples.map(([q, x, y]) => (
              <button
                key={q}
                type="button"
                onClick={() => start(q, x, y)}
                className="rounded-lg border border-slate-800 bg-slate-900/50 px-4 py-2.5 text-left text-sm text-slate-300 hover:border-emerald-500/50"
              >
                {q}
                <span className="mt-0.5 block text-xs text-slate-500">
                  {[x, y].map((id) => personas.find((p) => p.id === id).name).join(' vs ')}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}

      {topic && <h2 className="pt-4 text-lg font-semibold text-slate-100">{topic}</h2>}
      {ROUNDS.map(([round, heading]) => {
        const said = turns.filter((t) => t.round === round).sort((x, y) => x.side.localeCompare(y.side))
        return (
          said.length > 0 && (
            <section key={round} className="mt-4 space-y-3">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">{heading}</h3>
              {said.map((t) => (
                <AnswerCard key={`${topic}-${round}-${t.side}`} d={t} title={t.persona_name} />
              ))}
            </section>
          )
        )
      })}
      {result && (
        <section className="mt-4 space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Summary</h3>
          {result.verdict ? (
            <AnswerCard d={result.verdict} title="Neutral judge" note="picks no winner" against="the debate" />
          ) : (
            <p className="text-sm text-slate-400">
              Neither investor&apos;s writings cover this, so there is nothing to debate. Try another question.
            </p>
          )}
          <FinishedTrace steps={result.trace} />
        </section>
      )}
      <div className="mt-4 space-y-4">
        {busy && <LiveTrace steps={steps} next={working(steps, turns)} />}
        {error && <ErrorNote text={error} />}
      </div>
    </div>
  )
}
