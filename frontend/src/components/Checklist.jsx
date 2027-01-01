import { useEffect, useState } from 'react'
import { getChecklist, getPersonas } from '../services/api'
import { ErrorNote } from './Message'

// Symbol and word as well as colour, so the result never depends on colour alone.
const STATUS = {
  pass: ['✓', 'Met', 'text-emerald-300 border-emerald-500/30 bg-emerald-500/10'],
  mixed: ['~', 'Partly', 'text-amber-300 border-amber-500/30 bg-amber-500/10'],
  fail: ['✕', 'Not met', 'text-rose-300 border-rose-500/30 bg-rose-500/10'],
  unknown: ['?', "Can't tell", 'text-slate-300 border-slate-500/30 bg-slate-500/10'],
}

const EXAMPLES = ['Coca-Cola', 'ITC', 'Apple']

function Source({ quote, c }) {
  return (
    <details className="mt-2 text-xs text-slate-500">
      <summary className="cursor-pointer hover:text-slate-300">
        “{quote}” — {c.book}, PDF p.{c.page}
      </summary>
      <p className="mt-2 max-h-60 overflow-auto whitespace-pre-wrap break-words border-l border-slate-800 pl-3 text-sm text-slate-300">
        {c.passage}
      </p>
    </details>
  )
}

function Criterion({ c }) {
  const [mark, word, cls] = STATUS[c.status]
  return (
    <li className="rounded-lg border border-slate-800 bg-slate-900/40 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`rounded-full border px-2.5 py-0.5 text-xs ${cls}`}>
          <span aria-hidden="true">{mark} </span>
          {word}
        </span>
        <h3 className="text-sm font-medium text-slate-100">{c.title}</h3>
      </div>
      <p className="mt-2 text-slate-200">{c.finding}</p>
      <p className="mt-1 text-xs text-slate-400">
        To meet it: {c.rule}{' '}
        <span className="text-slate-500">
          {c.cutoff === 'book' ? '(Cutoff from the book)' : '(Our cutoff: the text gives no number)'}
        </span>
      </p>
      <Source quote={c.quote} c={c.citation} />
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
    <details className="mt-4 text-sm">
      <summary className="cursor-pointer text-xs text-slate-500 hover:text-slate-300">
        Yearly accounts used ({currency})
      </summary>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full text-right text-xs text-slate-300">
          <thead className="text-slate-500">
            <tr>
              <th scope="col" className="py-1 text-left font-normal">Year ending</th>
              {years.map((y) => (
                <th key={y.year_end} scope="col" className="py-1 pl-3 font-normal">{y.year_end.slice(0, 7)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ROWS.map(([key, label]) => (
              <tr key={key} className="border-t border-slate-800">
                <th scope="row" className="py-1 text-left font-normal text-slate-400">{label}</th>
                {years.map((y) => (
                  <td key={y.year_end} className="py-1 pl-3">{y[key] == null ? '–' : short.format(y[key])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}

export default function Checklist() {
  const [personas, setPersonas] = useState([])
  const [persona, setPersona] = useState('buffett')
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    getPersonas()
      .then((all) => setPersonas(all.filter((p) => p.has_checklist && p.available)))
      .catch(() => setError("Can't load the investors. Is the backend running?"))
  }, [])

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

  return (
    <div className="flex flex-1 flex-col pb-6">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          check(input)
        }}
        className="space-y-3 border-b border-slate-800 pb-4"
      >
        <div role="group" aria-label="Whose criteria?" className="flex flex-wrap gap-2">
          {personas.map((p) => (
            <button
              key={p.id}
              type="button"
              aria-pressed={p.id === persona}
              disabled={busy}
              // With a result on screen, switching investor rechecks the same company.
              onClick={() => (result ? check(result.symbol, p.id) : setPersona(p.id))}
              className={`rounded-full border px-3 py-1.5 text-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 ${
                p.id === persona
                  ? 'border-emerald-500 bg-emerald-500/15 text-emerald-300'
                  : 'border-slate-700 text-slate-300 hover:border-slate-500'
              }`}
            >
              {p.name}
            </button>
          ))}
        </div>
        <div className="flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Company or ticker, e.g. ITC.NS"
            maxLength={100}
            disabled={busy}
            aria-label="Company or ticker"
            className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={busy || !input.trim() || !personas.length}
            className="shrink-0 rounded-lg bg-emerald-500 px-5 py-2.5 font-medium text-slate-950 hover:bg-emerald-400 disabled:opacity-40"
          >
            Check
          </button>
        </div>
        <p className="text-xs text-slate-500">
          Plain arithmetic on the company&apos;s accounts, no AI. Marks and Dalio aren&apos;t here because their
          texts set no tests for a single company.
        </p>
      </form>

      {!result && !error && !busy && (
        <div className="flex flex-wrap items-center gap-2 pt-4 text-sm text-slate-400">
          Try:
          {EXAMPLES.map((name) => (
            <button
              key={name}
              type="button"
              disabled={!personas.length}
              onClick={() => check(name)}
              className="rounded-lg border border-slate-800 bg-slate-900/50 px-3 py-1.5 text-slate-300 hover:border-emerald-500/50"
            >
              {name}
            </button>
          ))}
        </div>
      )}
      {busy && <p role="status" className="animate-pulse pt-4 text-sm text-slate-500">Getting the accounts…</p>}
      {error && <div className="pt-4"><ErrorNote text={error} /></div>}

      {result && !busy && (
        <div className="pt-4">
          <h2 className="text-lg font-semibold text-slate-100">
            {result.name} <span className="font-normal text-slate-500">({result.symbol})</span>
          </h2>
          <p className="text-sm text-slate-300">
            Meets {result.met} of the {result.measured} {result.persona_name} criteria that could be measured
          </p>
          <p className="mt-0.5 text-xs text-slate-500">
            {result.currency} {result.price.toLocaleString()}
            {result.pe != null && ` · P/E ${result.pe}`} · {result.source}, {result.as_of}. Wrong company? Use its ticker.
          </p>
          <ul className="mt-4 space-y-3">
            {result.criteria.map((c) => (
              <Criterion key={c.id} c={c} />
            ))}
          </ul>
          <h3 className="mb-2 mt-6 text-xs font-semibold uppercase tracking-wider text-slate-500">
            For you to judge: numbers can&apos;t answer these
          </h3>
          <ul className="space-y-3">
            {result.judge.map((j) => (
              <li key={j.question} className="rounded-lg border border-dashed border-slate-800 p-4 text-slate-200">
                {j.question}
                <Source quote={j.quote} c={j.citation} />
              </li>
            ))}
          </ul>
          <Accounts years={result.years} currency={result.financial_currency} />
          <p className="mt-4 text-xs text-slate-500">{result.note}</p>
        </div>
      )}
    </div>
  )
}
