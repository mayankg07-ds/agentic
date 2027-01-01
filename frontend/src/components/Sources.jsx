import { forwardRef } from 'react'

const KIND = { textbook: 'Textbook', upload: 'Your upload', market: 'Live data' }

const SourceCard = forwardRef(function SourceCard({ n, c, open, onToggle }, ref) {
  const isTable = c.passage.includes('|') && c.passage.includes('---')
  return (
    <li
      ref={ref}
      className={`rounded-lg border bg-slate-900/70 transition-colors ${
        open ? 'border-emerald-500/60' : 'border-slate-800'
      }`}
    >
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="flex w-full items-center gap-3 px-3 py-2 text-left"
      >
        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded bg-emerald-500/15 text-xs font-semibold text-emerald-300">
          {n}
        </span>
        <span className="min-w-0 flex-1 truncate text-sm text-slate-200">
          {c.book}
          {c.page && <span className="text-slate-500"> · PDF p.{c.page}</span>}
        </span>
        {KIND[c.kind] && (
          <span className="shrink-0 rounded border border-sky-500/30 bg-sky-500/10 px-1.5 py-0.5 text-xs text-sky-300">
            {KIND[c.kind]}
          </span>
        )}
        <span className="text-xs text-slate-500">{open ? 'Hide' : 'Show'}</span>
      </button>
      {open && (
        <div className="border-t border-slate-800 px-3 py-3">
          <p className="mb-2 text-xs text-slate-500">
            {c.author}
            {c.kind !== 'market' && ` · relevance ${Math.round(c.score * 100)}%`}
          </p>
          <pre
            className={`max-h-72 overflow-auto whitespace-pre-wrap break-words text-sm text-slate-300 ${
              isTable ? 'font-mono text-xs' : 'font-sans'
            }`}
          >
            {c.passage}
          </pre>
        </div>
      )}
    </li>
  )
})

export default function Sources({ citations, openIdx, setOpenIdx, refs }) {
  if (!citations.length) return null
  return (
    <div className="mt-4">
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
        Sources
      </h3>
      <ul className="space-y-2">
        {citations.map((c, i) => (
          <SourceCard
            key={c.chunk_id}
            n={i + 1}
            c={c}
            open={openIdx === i + 1}
            onToggle={() => setOpenIdx(openIdx === i + 1 ? null : i + 1)}
            ref={(el) => (refs.current[i + 1] = el)}
          />
        ))}
      </ul>
    </div>
  )
}
