import { useEffect, useState } from 'react'
import { streamDebate } from '../services/api'
import { DEBATE } from '../demo/questions'
import { isDemo } from '../demo/demoMode'
import AnswerCard from './AnswerCard'
import Examples from './Examples'
import { ErrorNote } from './Notes'
import Shelf, { Desk } from './Shelf'
import { FinishedTrace, LiveTrace } from './Trace'

const EXAMPLES = [
  ...DEBATE,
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

export default function Debate({ personas, run }) {
  const [sides, setSides] = useState(['buffett', 'marks'])
  const [input, setInput] = useState('')
  const [topic, setTopic] = useState('')
  const [busy, setBusy] = useState(false)
  const [steps, setSteps] = useState([])
  const [turns, setTurns] = useState([])
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  const start = async (text, a = sides[0], b = sides[1]) => {
    const q = text.trim()
    if (!q || busy) return
    setInput(q)
    setTopic(q)
    setSides([a, b])
    setSteps([])
    setTurns([])
    setResult(null)
    setError('')
    setBusy(true)
    try {
      const data = await streamDebate(q, a, b, {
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

  useEffect(() => {
    if (run) start(run.topic, run.a, run.b)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run])

  const name = (id) => personas.find((p) => p.id === id)?.name || ''
  const ready = (id) => personas.some((p) => p.id === id && p.available)
  // There are always two sides: a new pick replaces the one picked longest ago.
  const pick = (id) => setSides((s) => (s.includes(id) ? s : [s[1], id]))
  const examples = (isDemo() ? DEBATE : EXAMPLES).filter(([, x, y]) => ready(x) && ready(y))

  return (
    <>
      <Desk
        title="Put two of them in an argument."
        shelf={<Shelf personas={personas} picked={sides} onPick={pick} disabled={busy} label="Who should debate?" />}
      >
        <p>
          {personas.length > 0 && `${name(sides[0])} against ${name(sides[1])}. Pick another book to swap one out. `}
          Each side argues only from that investor&apos;s own writings, and these aren&apos;t their actual words.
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
            placeholder="What should they debate?"
            maxLength={500}
            disabled={busy}
            aria-label="Debate question"
            className="field flex-1"
          />
          <button type="submit" disabled={busy || !input.trim() || !sides.every(ready)} className="btn">
            Debate
          </button>
        </form>

        {!topic && examples.length > 0 && (
          <div className="pt-9">
            <Examples
              title="Some things they would argue about"
              items={examples.map(([q, x, y]) => [q, `${name(x)} against ${name(y)}`, () => start(q, x, y)])}
            />
          </div>
        )}

        {topic && <h3 className="max-w-[40ch] pt-10 font-book text-2xl font-semibold leading-snug break-words text-balance">{topic}</h3>}
        {ROUNDS.map(([round, heading]) => {
          const said = turns.filter((t) => t.round === round).sort((x, y) => x.side.localeCompare(y.side))
          return (
            said.length > 0 && (
              <section key={round} className={`debate-${round} mt-8`}>
                <h4 className="font-book text-lg font-semibold">{heading}</h4>
                <div className="mt-4 grid items-start gap-x-12 gap-y-10 lg:grid-cols-2">
                  {said.map((t) => (
                    <div key={`${topic}-${t.side}`} className={t.side === 'b' ? 'lg:col-start-2' : ''}>
                      <AnswerCard d={t} id={t.persona} title={t.persona_name} stacked />
                    </div>
                  ))}
                </div>
              </section>
            )
          )
        })}
        {result && (
          <section className="debate-verdict mt-10 border-t border-rule pt-8">
            {result.verdict ? (
              <AnswerCard d={result.verdict} title="Neutral judge" note="sums up and picks no winner" against="the debate" stacked />
            ) : (
              <p className="max-w-[68ch]">
                Neither investor&apos;s writings cover this, so there is nothing to debate. Try another question.
              </p>
            )}
            <FinishedTrace steps={result.trace} />
          </section>
        )}
        <div className="mt-8 space-y-6">
          {busy && <LiveTrace steps={steps} next={working(steps, turns)} />}
          {error && <ErrorNote text={error} />}
        </div>
      </div>
    </>
  )
}
