import { useEffect, useState } from 'react'
import { getPersonas, streamCompare } from '../services/api'
import AnswerCard from './AnswerCard'
import { ErrorNote } from './Message'
import { FinishedTrace, LiveTrace } from './Trace'

const MAX = 3
const EXAMPLES = [
  ['Is it better to diversify widely or own a few things you know well?', ['buffett', 'dalio', 'lynch']],
  ["Is Coca-Cola attractive at today's price?", ['buffett', 'graham', 'lynch']],
  ['What is risk, and how should I deal with it?', ['marks', 'graham', 'dalio']],
]

export default function Compare() {
  const [personas, setPersonas] = useState([])
  const [picked, setPicked] = useState(['buffett', 'graham', 'lynch'])
  const [input, setInput] = useState('')
  const [asked, setAsked] = useState(null) // {question, ids}: what is on screen, whatever is picked now
  const [busy, setBusy] = useState(false)
  const [steps, setSteps] = useState([])
  const [answers, setAnswers] = useState([])
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    getPersonas()
      .then(setPersonas)
      .catch(() => setError("Can't load the investors. Is the backend running?"))
  }, [])

  const name = (id) => personas.find((p) => p.id === id)?.name
  const ready = (ids) => ids.every((id) => personas.some((p) => p.id === id && p.available))
  const toggle = (id) => setPicked((all) => (all.includes(id) ? all.filter((x) => x !== id) : [...all, id]))

  const start = async (text, ids = picked) => {
    const question = text.trim()
    if (!question || busy) return
    setInput(question)
    setPicked(ids)
    setAsked({ question, ids })
    setSteps([])
    setAnswers([])
    setResult(null)
    setError('')
    setBusy(true)
    try {
      const data = await streamCompare(question, ids, {
        onStep: (s) => setSteps((all) => [...all, s]),
        onAnswer: (a) => setAnswers((all) => [...all, a]),
      })
      setAnswers(data.answers)
      setResult(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const columns = asked?.ids.length === 2 ? 'lg:grid-cols-2' : 'lg:grid-cols-3'
  const next = !steps.length
    ? "Searching each investor's writings…"
    : answers.length < asked?.ids.length
      ? 'Writing and checking the answers…'
      : 'Summing up…'

  return (
    <div className="flex flex-1 flex-col pb-6">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          start(input)
        }}
        className="space-y-3 border-b border-slate-800 pb-4"
      >
        <div role="group" aria-label="Investors to compare" className="flex flex-wrap gap-2">
          {personas.map((p) => {
            const on = picked.includes(p.id)
            return (
              <button
                key={p.id}
                type="button"
                aria-pressed={on}
                disabled={busy || !p.available || (!on && picked.length >= MAX)}
                title={p.philosophy}
                onClick={() => toggle(p.id)}
                className={`rounded-full border px-3 py-1.5 text-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 disabled:opacity-40 ${
                  on ? 'border-emerald-500 bg-emerald-500/15 text-emerald-300' : 'border-slate-700 text-slate-300 hover:border-slate-500'
                }`}
              >
                {p.name}
              </button>
            )
          })}
        </div>
        <div className="flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask them all one question…"
            maxLength={500}
            disabled={busy}
            aria-label="Question for every investor"
            className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={busy || !input.trim() || picked.length < 2 || !ready(picked)}
            className="shrink-0 rounded-lg bg-emerald-500 px-5 py-2.5 font-medium text-slate-950 hover:bg-emerald-400 disabled:opacity-40"
          >
            Compare
          </button>
        </div>
        <p className="text-xs text-slate-500">
          Pick two or three. Each answer uses only that investor&apos;s own writings. These are not their actual words.
        </p>
      </form>

      {!asked && personas.length > 0 && (
        <div className="pt-4">
          <p className="mb-3 text-sm text-slate-400">Try a comparison:</p>
          <div className="flex flex-col gap-2">
            {EXAMPLES.filter(([, ids]) => ready(ids)).map(([q, ids]) => (
              <button
                key={q}
                type="button"
                onClick={() => start(q, ids)}
                className="rounded-lg border border-slate-800 bg-slate-900/50 px-4 py-2.5 text-left text-sm text-slate-300 hover:border-emerald-500/50"
              >
                {q}
                <span className="mt-0.5 block text-xs text-slate-500">{ids.map(name).join(' · ')}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {asked && <h2 className="pt-4 text-lg font-semibold text-slate-100">{asked.question}</h2>}
      {result?.summary && (
        <section className="mt-4">
          <AnswerCard d={result.summary} title="In short" note="neutral summary, picks no winner" against="the answers" />
        </section>
      )}
      {result && !result.summary && (
        <p className="mt-4 text-sm text-slate-400">
          Fewer than two of these investors&apos; writings cover this, so there is nothing to compare. Try another question.
        </p>
      )}
      {answers.length > 0 && (
        <div className={`mt-4 grid grid-cols-1 items-start gap-4 ${columns}`}>
          {asked.ids
            .map((id) => answers.find((a) => a.persona === id))
            .filter(Boolean)
            .map((a) => (
              <div key={a.persona} className="min-w-0">
                <AnswerCard d={a} title={a.persona_name} />
              </div>
            ))}
        </div>
      )}
      <div className="mt-4 space-y-4">
        {result && <FinishedTrace steps={result.trace} />}
        {busy && <LiveTrace steps={steps} next={next} />}
        {error && <ErrorNote text={error} />}
      </div>
    </div>
  )
}
