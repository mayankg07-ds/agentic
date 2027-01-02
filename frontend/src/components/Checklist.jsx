import { useEffect, useState } from 'react'
import { getChecklist } from '../services/api'
import { isDemo } from '../demo/demoMode'
import { HOLDINGS } from '../demo/questions'
import { list } from '../lib/investors'
import { STATUS } from '../lib/status'
import Mark from './Mark'
import { ErrorNote } from './Notes'
import Shelf, { Desk } from './Shelf'
import { Passage } from './Sources'

const EXAMPLES = ['Coca-Cola', 'ITC', 'Apple']

// The investor's words, as a note in the margin. The passage opens with those words marked.
function Quote({ quote, c }) {
  return (
    <details className="group text-sm">
      <summary className="list-none leading-relaxed [&::-webkit-details-marker]:hidden">
        <mark className="group-open:bg-transparent">“{quote}”</mark>
        <span className="mt-1.5 block text-soft underline decoration-[#94a097] underline-offset-4">
          {c.book}, PDF page {c.page}
        </span>
      </summary>
      <p className="mt-3 max-h-64 overflow-auto whitespace-pre-wrap break-words leading-relaxed">
        <Passage text={c.passage} quote={quote} />
      </p>
    </details>
  )
}

function Row({ children, quote, c }) {
  return (
    <li className="entry entry-margin">
      <div className="py-5">{children}</div>
      <div className="margin pb-5 lg:py-5">
        <Quote quote={quote} c={c} />
      </div>
    </li>
  )
}

const ROWS = [
  ['net_income', 'Net profit'],
  ['equity', 'Equity'],
  ['total_debt', 'Total debt'],
  ['free_cash_flow', 'Free cash flow'],
  ['shares', 'Shares'],
]

const short = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 })

function Accounts({ years, currency }) {
  if (!years.length) return null
  return (
    <details className="mt-8 text-sm">
      <summary className="w-fit hover:underline">The yearly accounts used, in {currency}</summary>
      <div className="mt-3 max-w-2xl overflow-x-auto">
        <table className="w-full text-right tabular-nums">
          <thead>
            <tr>
              <th scope="col" className="py-1.5 text-left font-semibold">Year ending</th>
              {years.map((y) => (
                <th key={y.year_end} scope="col" className="py-1.5 pl-4 font-semibold whitespace-nowrap">{y.year_end.slice(0, 7)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ROWS.map(([key, label]) => (
              <tr key={key} className="border-t border-rule">
                <th scope="row" className="py-1.5 text-left font-normal whitespace-nowrap">{label}</th>
                {years.map((y) => (
                  <td key={y.year_end} className="py-1.5 pl-4">{y[key] == null ? '–' : short.format(y[key])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}

export default function Checklist({ personas: everyone, run }) {
  const personas = everyone.filter((p) => p.has_checklist && p.available)
  const [persona, setPersona] = useState('buffett')
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  const check = async (company, who = persona) => {
    const name = company.trim()
    if (!name || busy) return
    setInput(name)
    setPersona(who)
    setError('')
    setBusy(true)
    try {
      setResult(await getChecklist(name, who))
    } catch (e) {
      setResult(null)
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    if (run) check(run.company, run.persona)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run])

  const examples = isDemo() ? HOLDINGS.map((h) => h.company) : EXAMPLES
  const without = everyone.filter((p) => !p.has_checklist).map((p) => p.name)

  return (
    <>
      <Desk
        title="Their tests, against a company's real accounts."
        shelf={
          <Shelf
            personas={everyone}
            picked={[persona]}
            // With a result on screen, another book rechecks the same company.
            onPick={(id) => (result ? check(result.symbol, id) : setPersona(id))}
            disabled={busy}
            allowed={(p) => p.has_checklist}
            label="Whose tests?"
          />
        }
      >
        <p>
          Plain arithmetic on the company&apos;s accounts, with no AI.
          {without.length > 0 && ` ${list(without)} set no tests for a single company, so their books stay put.`}
        </p>
      </Desk>
      <div className="sheet pb-12">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            check(input)
          }}
          className="flex max-w-xl gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Company or ticker, such as ITC.NS"
            maxLength={100}
            disabled={busy}
            aria-label="Company or ticker"
            className="field flex-1"
          />
          <button type="submit" disabled={busy || !input.trim() || !personas.length} className="btn">
            Check
          </button>
        </form>

        {!result && !error && !busy && (
          <p className="flex flex-wrap gap-x-5 gap-y-2 pt-6">
            <span className="text-soft">Try one:</span>
            {examples.map((name) => (
              <button key={name} type="button" disabled={!personas.length} onClick={() => check(name)} className="link">
                {name}
              </button>
            ))}
          </p>
        )}
        {busy && <p role="status" className="reading mt-8 px-1">Getting the accounts…</p>}
        {error && <div className="pt-8"><ErrorNote text={error} /></div>}

        {result && !busy && (
          <div className="checklist-result pt-9">
            <h3 className="font-book text-2xl font-semibold leading-snug">
              {result.name} meets {result.met} of {result.measured}
            </h3>
            <p className="mt-2 max-w-[68ch] text-soft">
              {result.persona_name}&apos;s tests that could be measured. {result.symbol} was at {result.currency}{' '}
              {result.price.toLocaleString()}
              {result.pe != null && `, a P/E of ${result.pe}`} ({result.source}, {result.as_of}). Wrong company? Use its ticker.
            </p>
            <ul className="mt-5 divide-y divide-rule border-y border-rule">
              {result.criteria.map((c) => (
                <Row key={c.id} quote={c.quote} c={c.citation}>
                  <h4 className="flex flex-wrap items-center gap-x-2.5 font-semibold">
                    <Mark status={c.status} />
                    {c.title}
                    <span className={STATUS[c.status][1]}>{STATUS[c.status][0]}</span>
                  </h4>
                  <p className="mt-2 max-w-[62ch] leading-relaxed">{c.finding}</p>
                  <p className="mt-2 max-w-[62ch] text-sm leading-relaxed text-soft">
                    To meet it: {c.rule} {c.cutoff === 'book' ? 'The cutoff is from the book.' : 'The text gives no number, so this cutoff is ours.'}
                  </p>
                </Row>
              ))}
            </ul>
            <h4 className="mt-10 font-book text-lg font-semibold">What you have to judge yourself</h4>
            <p className="mt-1 text-soft">{result.persona_name} also asks these, and no figure can answer them.</p>
            <ul className="mt-4 divide-y divide-rule border-y border-rule">
              {result.judge.map((j) => (
                <Row key={j.question} quote={j.quote} c={j.citation}>
                  <p className="max-w-[62ch]">{j.question}</p>
                </Row>
              ))}
            </ul>
            <Accounts years={result.years} currency={result.financial_currency} />
            <p className="mt-6 max-w-[68ch] text-sm text-soft">{result.note}</p>
          </div>
        )}
      </div>
    </>
  )
}
