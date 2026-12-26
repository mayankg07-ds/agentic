// Renders an answer: paragraphs, **bold**, and [n] markers as clickable chips.
const TOKEN = /(\[\d+\]|\*\*[^*]+\*\*)/g

function Inline({ text, onCite }) {
  return text.split(TOKEN).map((part, i) => {
    const cite = part.match(/^\[(\d+)\]$/)
    if (cite) {
      const n = Number(cite[1])
      return (
        <button
          key={i}
          type="button"
          onClick={() => onCite(n)}
          aria-label={`Show source ${n}`}
          className="mx-0.5 inline-flex h-5 min-w-5 -translate-y-0.5 items-center justify-center rounded bg-emerald-500/15 px-1 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/30 focus:outline-none focus:ring-2 focus:ring-emerald-400"
        >
          {n}
        </button>
      )
    }
    const bold = part.match(/^\*\*([^*]+)\*\*$/)
    if (bold) return <strong key={i}>{bold[1]}</strong>
    return part
  })
}

export default function AnswerText({ text, onCite }) {
  return (
    <div className="space-y-3 leading-relaxed text-slate-100">
      {text.split(/\n{2,}/).map((para, i) => (
        <p key={i} className="whitespace-pre-line">
          <Inline text={para} onCite={onCite} />
        </p>
      ))}
    </div>
  )
}
