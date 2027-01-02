import { useEffect, useState } from 'react'
import { streamCompare } from '../services/api'
import { COMPARE } from '../demo/questions'
import { isDemo } from '../demo/demoMode'
import { list } from '../lib/investors'
import AnswerCard from './AnswerCard'
import Examples from './Examples'
import { ErrorNote } from './Notes'
import Shelf, { Desk } from './Shelf'
import { FinishedTrace, LiveTrace } from './Trace'

const MAX = 3
const EXAMPLES = [
  ...COMPARE,
  ["Is Coca-Cola attractive at today's price?", ['buffett', 'graham', 'lynch']],
  ['What is risk, and how should I deal with it?', ['marks', 'graham', 'dalio']],
]

export default function Compare({ personas, run }) {
  const [picked, setPicked] = useState(['buffett', 'dalio', 'lynch'])
  const [input, setInput] = useState('')
  const [asked, setAsked] = useState(null) // {question, ids}: what is on screen, whatever is picked now
  const [busy, setBusy] = useState(false)
  const [steps, setSteps] = useState([])
  const [answers, setAnswers] = useState([])
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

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

  useEffect(() => {
    if (run) start(run.question, run.ids)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run])

  const next = !steps.length
    ? "Searching each investor's writings…"
    : answers.length < asked?.ids.length
      ? 'Writing and checking the answers…'
      : 'Summing up…'
  const examples = (isDemo() ? COMPARE : EXAMPLES).filter(([, ids]) => ready(ids))

  return (
    <>
      <Desk
        title="One question, two or three answers."
        shelf={
          <Shelf
            personas={personas}
            picked={picked}
            onPick={toggle}
            disabled={busy}
            full={picked.length >= MAX}
            label="Investors to compare"
          />
        }
      >
        <p>
          {picked.length < 2
            ? 'Take two or three books off the shelf.'
            : `You'll hear from ${list(picked.map((id) => name(id) || ''))}.`}{' '}
          Each answer uses only that investor&apos;s own writings, and isn&apos;t their actual words.
        </p>
      </Desk>
      <div className="sheet pb-12">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            start(input)
          }}
          className="flex max-w-3xl gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask them all one question"
            maxLength={500}
            disabled={busy}
            aria-label="Question for every investor"
            className="field flex-1"
          />
          <button type="submit" disabled={busy || !input.trim() || picked.length < 2 || !ready(picked)} className="btn">
            Compare
          </button>
        </form>

        {!asked && examples.length > 0 && (
          <div className="pt-9">
            <Examples
              title="Some questions they see differently"
              items={examples.map(([q, ids]) => [q, list(ids.map(name)), () => start(q, ids)])}
            />
          </div>
        )}

        {asked && <h3 className="max-w-[40ch] pt-10 font-book text-2xl font-semibold leading-snug break-words text-balance">{asked.question}</h3>}
        {result?.summary && (
          <section className="compare-summary mt-6">
            <AnswerCard d={result.summary} title="In short" note="a neutral summary that picks no winner" against="the answers" stacked />
          </section>
        )}
        {result && !result.summary && (
          <p className="mt-6 max-w-[68ch]">
            Fewer than two of these investors&apos; writings cover this, so there is nothing to compare. Try another question.
          </p>
        )}
        {answers.length > 0 && (
          <div className={`compare-answers mt-9 grid items-start gap-x-10 gap-y-12 ${asked.ids.length === 2 ? 'lg:grid-cols-2' : 'lg:grid-cols-3'}`}>
            {asked.ids
              .map((id) => answers.find((a) => a.persona === id))
              .filter(Boolean)
              .map((a) => (
                <AnswerCard key={a.persona} d={a} id={a.persona} title={a.persona_name} stacked />
              ))}
          </div>
        )}
        <div className="mt-8 space-y-6">
          {result && <FinishedTrace steps={result.trace} />}
          {busy && <LiveTrace steps={steps} next={next} />}
          {error && <ErrorNote text={error} />}
        </div>
      </div>
    </>
  )
}
