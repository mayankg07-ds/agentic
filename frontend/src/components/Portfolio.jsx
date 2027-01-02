import { Fragment, useEffect, useState } from 'react'
import { checkPortfolio } from '../services/api'
import { isDemo } from '../demo/demoMode'
import { HOLDINGS } from '../demo/questions'
import { loadHoldings, saveHoldings } from '../lib/holdings'
import { cloth } from '../lib/investors'
import { STATUS } from '../lib/status'
import Mark from './Mark'
import { ErrorNote } from './Notes'
import { Desk } from './Shelf'

const MAX = 15
const EMPTY = { company: '', shares: '' }
const asRows = (list) => list.map((h) => ({ company: h.company, shares: String(h.shares ?? '') }))
const first = () => {
  const saved = isDemo() ? HOLDINGS : loadHoldings()
  return saved.length ? asRows(saved) : [EMPTY]
}

// One holding against one investor: a mark per test, and the findings when opened.
function Cell({ check, name, holding, open, onToggle }) {
  return (
    <button
      type="button"
      aria-expanded={open}
      aria-label={`${holding}, ${name}: meets ${check.met} of ${check.measured}`}
      onClick={onToggle}
      className={`flex w-full flex-wrap items-center gap-x-3 gap-y-1 rounded-[3px] px-2 py-2 text-left ${open ? 'bg-marker' : 'hover:bg-[#eaf0e7]'}`}
    >
      <span className="w-32 shrink-0 text-sm md:hidden">{name}</span>
      <span className="flex gap-1">
        {check.criteria.map((c) => (
          <Mark key={c.id} status={c.status} size={17} />
        ))}
      </span>
      <span className="text-sm whitespace-nowrap tabular-nums">
        {check.measured ? `${check.met} of ${check.measured}` : 'No figures'}
      </span>
    </button>
  )
}

function Findings({ row, investor, onOpen }) {
  const check = row.checks[investor.id]
  return (
    <div className="max-w-[72ch] px-2 pb-6 pt-2">
      <p className="font-semibold">
        {row.name} by {investor.name}&apos;s tests
      </p>
      <ul className="mt-3 space-y-2.5">
        {check.criteria.map((c) => (
          <li key={c.id} className="flex gap-2.5">
            <span className="pt-0.5">
              <Mark status={c.status} size={17} label={STATUS[c.status][0]} />
            </span>
            <span>
              <span className="font-medium">{c.title}.</span> {c.finding}
            </span>
          </li>
        ))}
      </ul>
      <button type="button" className="link mt-4" onClick={onOpen}>
        See the full checklist, with the quotes
      </button>
    </div>
  )
}

export default function Portfolio({ run, openChecklist }) {
  const [rows, setRows] = useState(first)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [open, setOpen] = useState(null) // "SYMBOL/investor"

  const change = (next) => {
    setRows(next)
    if (!isDemo()) saveHoldings(next.filter((r) => r.company.trim()))
  }
  const edit = (i, patch) => change(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)))
  const filled = rows.filter((r) => r.company.trim())
  const wrong = filled.find((r) => r.shares !== '' && !(Number(r.shares) > 0))

  const check = async (list = filled) => {
    if (!list.length || busy) return
    setError('')
    setOpen(null)
    setBusy(true)
    try {
      setResult(await checkPortfolio(list.map((r) => ({ company: r.company.trim(), shares: r.shares === '' ? null : Number(r.shares) }))))
    } catch (e) {
      setResult(null)
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    if (run) check()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run])

  const weighted = result?.holdings.some((h) => h.weight_pct != null)

  return (
    <>
      <Desk title="What would they make of your portfolio?">
        <p>
          Every company you hold, against the tests of all the investors who set any. Your list stays in this browser, and
          the server doesn&apos;t keep it.
        </p>
      </Desk>
      <div className="sheet mt-3 pb-12">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            check()
          }}
          className="holdings-form max-w-xl"
        >
          <div aria-hidden="true" className="mb-1.5 flex gap-2 text-sm text-soft">
            <span className="flex-1">Company or ticker</span>
            <span className="w-28">Shares (optional)</span>
            <span className="w-9" />
          </div>
          <ul className="space-y-2">
            {rows.map((r, i) => (
              <li key={i} className="flex gap-2">
                <input
                  value={r.company}
                  onChange={(e) => edit(i, { company: e.target.value })}
                  placeholder={i === 0 ? 'ITC.NS' : ''}
                  maxLength={100}
                  disabled={busy}
                  aria-label={`Company ${i + 1}`}
                  className="field flex-1 !py-2"
                />
                <input
                  value={r.shares}
                  onChange={(e) => edit(i, { shares: e.target.value })}
                  inputMode="decimal"
                  disabled={busy}
                  aria-label={`Shares of company ${i + 1}, optional`}
                  aria-invalid={r.shares !== '' && !(Number(r.shares) > 0)}
                  className="field w-28 !py-2 tabular-nums"
                />
                <button
                  type="button"
                  disabled={busy}
                  aria-label={`Remove ${r.company || `company ${i + 1}`}`}
                  onClick={() => change(rows.length > 1 ? rows.filter((_, j) => j !== i) : [EMPTY])}
                  className="w-9 rounded-[3px] text-xl text-soft hover:bg-[#eaf0e7] hover:text-ink"
                >
                  <span aria-hidden="true">×</span>
                </button>
              </li>
            ))}
          </ul>
          {wrong && <p className="mt-2 text-sm text-fail">Shares of {wrong.company} must be a number above zero.</p>}
          <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-3">
            <button type="submit" disabled={busy || !filled.length || Boolean(wrong)} className="btn">
              Check portfolio
            </button>
            <button type="button" className="link" disabled={busy || rows.length >= MAX} onClick={() => setRows([...rows, EMPTY])}>
              Add a holding
            </button>
            {!filled.length && (
              <button type="button" className="link" onClick={() => change(asRows(HOLDINGS))}>
                Fill in an example
              </button>
            )}
          </div>
        </form>

        {busy && <p role="status" className="reading mt-8 px-1">Getting every company&apos;s accounts…</p>}
        {error && <div className="pt-8"><ErrorNote text={error} /></div>}

        {result && !busy && (
          <div className="pt-10">
            {result.failed.length > 0 && (
              <ul role="alert" className="mb-6 max-w-[68ch] space-y-1 rounded-[3px] bg-[#f6ecd2] px-4 py-3 text-sm">
                {result.failed.map((f) => (
                  <li key={f.company}>{f.message} Check the spelling, or use its ticker.</li>
                ))}
              </ul>
            )}
            {result.holdings.length > 0 && (
              <>
                <table className="portfolio-table block w-full text-left md:table">
                  <thead className="hidden md:table-header-group">
                    <tr className="align-bottom">
                      <th scope="col" className="pb-3 pr-4 font-semibold">Holding</th>
                      {result.investors.map((i) => (
                        <th key={i.id} scope="col" className="px-2 pb-3 font-semibold">
                          <span aria-hidden="true" className="mb-2 block h-2 w-full rounded-t-[2px]" style={{ background: cloth(i.id) }} />
                          {i.name}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="block md:table-row-group">
                    {result.holdings.map((h) => {
                      const shown = result.investors.find((i) => open === `${h.symbol}/${i.id}`)
                      return (
                        <Fragment key={h.symbol}>
                          <tr className="block border-t border-rule py-3 align-top md:table-row">
                            <th scope="row" className="block py-2 pr-4 font-normal md:table-cell md:w-[30%]">
                              <span className="font-semibold">{h.name}</span>
                              <span className="block text-sm text-soft">
                                {h.symbol}, {h.currency} {h.price.toLocaleString()}
                              </span>
                              {h.weight_pct != null && (
                                <span className="mt-1 block text-sm">{h.weight_pct}% of the portfolio</span>
                              )}
                            </th>
                            {h.not_checked ? (
                              <td colSpan={result.investors.length} className="block px-2 py-2 text-sm text-soft md:table-cell">
                                {h.not_checked}
                              </td>
                            ) : (
                              result.investors.map((i) => {
                                const key = `${h.symbol}/${i.id}`
                                return (
                                  <td key={i.id} className="block md:table-cell md:py-1">
                                    <Cell
                                      check={h.checks[i.id]}
                                      name={i.name}
                                      holding={h.name}
                                      open={open === key}
                                      onToggle={() => setOpen(open === key ? null : key)}
                                    />
                                  </td>
                                )
                              })
                            )}
                          </tr>
                          {shown && (
                            <tr className="block md:table-row">
                              <td colSpan={result.investors.length + 1} className="block md:table-cell">
                                <Findings row={h} investor={shown} onOpen={() => openChecklist(h.symbol, shown.id)} />
                              </td>
                            </tr>
                          )}
                        </Fragment>
                      )
                    })}
                  </tbody>
                  <tfoot className="block md:table-footer-group">
                    <tr className="block border-t-2 border-ink py-3 md:table-row">
                      <th scope="row" className="block py-3 font-semibold md:table-cell">All tests met</th>
                      {result.investors.map((i) => (
                        <td key={i.id} className="flex gap-3 px-2 py-1 font-semibold tabular-nums md:table-cell md:py-3">
                          <span className="w-32 text-sm font-normal md:hidden">{i.name}</span>
                          {i.met} of {i.measured}
                        </td>
                      ))}
                    </tr>
                  </tfoot>
                </table>
                <ul className="mt-5 flex flex-wrap gap-x-5 gap-y-2 text-sm">
                  {Object.entries(STATUS).map(([s, [word]]) => (
                    <li key={s} className="flex items-center gap-1.5">
                      <Mark status={s} size={16} />
                      {word}
                    </li>
                  ))}
                </ul>
              </>
            )}
            <p className="mt-5 max-w-[68ch] text-sm text-soft">
              {!weighted && result.why_no_weights} {result.note} A company can be listed on several exchanges. If this is the
              wrong one, use the ticker, such as HDFCBANK.NS.
            </p>
          </div>
        )}
      </div>
    </>
  )
}
