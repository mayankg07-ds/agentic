import { useRef, useState } from 'react'
import AnswerText from './AnswerText'
import Sources from './Sources'
import { FinishedTrace } from './Trace'

const EVIDENCE = {
  strong: ['Strong evidence', 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30'],
  partial: ['Partial evidence', 'text-amber-300 bg-amber-500/10 border-amber-500/30'],
  weak: ['Weak evidence', 'text-rose-300 bg-rose-500/10 border-rose-500/30'],
  refused: ['Not covered by the sources', 'text-slate-300 bg-slate-500/10 border-slate-500/30'],
  none: ['No sources found', 'text-rose-300 bg-rose-500/10 border-rose-500/30'],
}

// Share of the answer's sentences that the sources support. Graded by a language model,
// so the tooltip says it is an estimate.
function Faithfulness({ score }) {
  const pct = Math.round(score * 100)
  const cls = pct >= 90 ? EVIDENCE.strong[1] : pct >= 70 ? EVIDENCE.partial[1] : EVIDENCE.weak[1]
  return (
    <span
      className={`rounded-full border px-2.5 py-0.5 text-xs ${cls}`}
      title="Estimated by an automatic check that compares each sentence with the sources"
    >
      {pct}% supported
    </span>
  )
}

const ROUTED = {
  name: 'chosen because you named them',
  topic: 'chosen to match your question',
}

export default function Message({ m }) {
  const [openIdx, setOpenIdx] = useState(null)
  const refs = useRef({})

  if (m.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-slate-800 px-4 py-2.5 text-slate-100">
          {m.text}
        </div>
      </div>
    )
  }

  if (m.error) {
    return (
      <div role="alert" className="rounded-lg border border-rose-800 bg-rose-950/50 p-4 text-sm text-rose-300">
        {m.error}
      </div>
    )
  }

  const d = m.data
  const [label, cls] = EVIDENCE[d.refused ? 'refused' : d.evidence] || EVIDENCE.partial
  const jump = (n) => {
    setOpenIdx(n)
    requestAnimationFrame(() =>
      refs.current[n]?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }),
    )
  }

  return (
    <div className="rounded-2xl rounded-bl-sm border border-slate-800 bg-slate-900/40 p-4">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className={`rounded-full border px-2.5 py-0.5 text-xs ${cls}`}>{label}</span>
        {d.faithfulness != null && <Faithfulness score={d.faithfulness} />}
        {!d.refused && d.faithfulness == null && (
          <span className="text-xs text-slate-500">Support not scored</span>
        )}
        <span className="text-sm font-medium text-slate-200">{d.persona_name}</span>
        {ROUTED[d.routed_by] && <span className="text-xs text-slate-500">{ROUTED[d.routed_by]}</span>}
      </div>
      <AnswerText text={d.answer} onCite={jump} />
      {d.unsupported?.length > 0 && (
        <div className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-xs text-amber-300">
          <p className="mb-1 font-medium">May go beyond the sources:</p>
          <ul className="list-disc space-y-1 pl-4">
            {d.unsupported.map((u, i) => (
              <li key={i}>
                {u.text}
                {u.reason && <span className="text-amber-300/70"> — {u.reason}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}
      {d.warnings?.length > 0 && (
        <ul className="mt-3 space-y-1 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-xs text-amber-300">
          {d.warnings.map((w, i) => (
            <li key={i}>⚠ {w}</li>
          ))}
        </ul>
      )}
      <Sources citations={d.citations} openIdx={openIdx} setOpenIdx={setOpenIdx} refs={refs} />
      <FinishedTrace steps={d.trace} />
    </div>
  )
}
