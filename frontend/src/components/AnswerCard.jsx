import { useRef, useState } from 'react'
import AnswerText from './AnswerText'
import Investor from './Investor'
import Mark from './Mark'
import Sources from './Sources'

const EVIDENCE = {
  strong: ['pass', 'Strong evidence.'],
  partial: ['mixed', 'Partial evidence.'],
  weak: ['fail', 'Weak evidence.'],
  refused: ['unknown', 'Not covered by the sources.'],
  none: ['fail', 'No sources found.'],
}

// Evidence is how well the search matched. Support is the share of the answer's sentences that
// the sources back up, graded by a language model, so it is called an automatic check.
function Support({ d, against }) {
  const found = EVIDENCE[d.refused ? 'refused' : d.evidence]
  const pct = d.faithfulness == null ? null : Math.round(d.faithfulness * 100)
  const checked = pct == null ? (d.refused ? '' : 'Support not scored.') : `Automatic check: ${pct}% of it is supported by ${against}.`
  if (!found && !checked) return null
  const status = pct == null ? found?.[0] || 'unknown' : pct < 70 ? 'fail' : pct < 90 || found?.[0] === 'mixed' ? 'mixed' : found?.[0] || 'pass'
  return (
    <p className="support mt-5 flex max-w-[68ch] items-start gap-2 text-sm text-soft">
      <Mark status={status} size={17} />
      <span>{[found?.[1], checked].filter(Boolean).join(' ')}</span>
    </p>
  )
}

function Doubts({ title, children }) {
  return (
    <div className="mt-4 max-w-[68ch] rounded-[3px] bg-[#f6ecd2] px-4 py-3 text-sm">
      {title && <p className="mb-1 font-semibold">{title}</p>}
      <ul className="space-y-1">{children}</ul>
    </div>
  )
}

// One checked piece of text with its doubts and sources: a chat answer, a debate turn, or a neutral
// summary (which has no sources of its own). `stacked` puts the sources underneath instead of in
// the margin, for places where several stand side by side.
export default function AnswerCard({ d, id, title, note, against = 'the sources', stacked, children }) {
  const [openIdx, setOpenIdx] = useState(null)
  const refs = useRef({})
  const jump = (n) => {
    setOpenIdx(n)
    requestAnimationFrame(() => refs.current[n]?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }))
  }
  const sources = d.citations?.length > 0 && (
    <Sources citations={d.citations} openIdx={openIdx} setOpenIdx={setOpenIdx} refs={refs} brief={stacked} />
  )

  return (
    <div className={`entry ${stacked ? '' : 'entry-margin'}`}>
      <div className="min-w-0">
        <Investor id={id} name={title} note={note} />
        <div className="mt-3">
          <AnswerText text={d.answer} onCite={jump} />
        </div>
        <Support d={d} against={against} />
        {d.unsupported?.length > 0 && (
          <Doubts title={`May go beyond ${against}:`}>
            {d.unsupported.map((u, i) => (
              <li key={i}>
                {u.text}
                {u.reason && <span className="block text-soft">{u.reason}</span>}
              </li>
            ))}
          </Doubts>
        )}
        {d.warnings?.length > 0 && (
          <Doubts>
            {d.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </Doubts>
        )}
        {children}
      </div>
      {sources && <div className="margin min-w-0">{sources}</div>}
    </div>
  )
}
