import { useRef, useState } from 'react'
import AnswerText from './AnswerText'
import Sources from './Sources'

const GREEN = 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30'
const AMBER = 'text-amber-300 bg-amber-500/10 border-amber-500/30'
const RED = 'text-rose-300 bg-rose-500/10 border-rose-500/30'
const GREY = 'text-slate-300 bg-slate-500/10 border-slate-500/30'

const EVIDENCE = {
  strong: ['Strong evidence', GREEN],
  partial: ['Partial evidence', AMBER],
  weak: ['Weak evidence', RED],
  refused: ['Not covered by the sources', GREY],
  none: ['No sources found', RED],
}

// Share of the answer's sentences that the sources support. Graded by a language model,
// so the tooltip says it is an estimate.
function Faithfulness({ score, against }) {
  const pct = Math.round(score * 100)
  return (
    <span
      className={`rounded-full border px-2.5 py-0.5 text-xs ${pct >= 90 ? GREEN : pct >= 70 ? AMBER : RED}`}
      title={`Estimated by an automatic check that compares each sentence with ${against}`}
    >
      {pct}% supported
    </span>
  )
}

// One checked piece of text with its badges, doubts and sources: a chat answer, a debate
// turn, or the judge's summary (which has no evidence level or sources of its own).
export default function AnswerCard({ d, title, note, against = 'the sources', children }) {
  const [openIdx, setOpenIdx] = useState(null)
  const refs = useRef({})
  const badge = EVIDENCE[d.refused ? 'refused' : d.evidence]
  const jump = (n) => {
    setOpenIdx(n)
    requestAnimationFrame(() =>
      refs.current[n]?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }),
    )
  }

  return (
    <div className="rounded-2xl rounded-bl-sm border border-slate-800 bg-slate-900/40 p-4">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium text-slate-200">{title}</span>
        {note && <span className="text-xs text-slate-500">{note}</span>}
        {badge && <span className={`rounded-full border px-2.5 py-0.5 text-xs ${badge[1]}`}>{badge[0]}</span>}
        {d.faithfulness != null && <Faithfulness score={d.faithfulness} against={against} />}
        {!d.refused && d.faithfulness == null && (
          <span className="text-xs text-slate-500">Support not scored</span>
        )}
      </div>
      <AnswerText text={d.answer} onCite={jump} />
      {d.unsupported?.length > 0 && (
        <div className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-xs text-amber-300">
          <p className="mb-1 font-medium">May go beyond {against}:</p>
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
      {d.citations && <Sources citations={d.citations} openIdx={openIdx} setOpenIdx={setOpenIdx} refs={refs} />}
      {children}
    </div>
  )
}
