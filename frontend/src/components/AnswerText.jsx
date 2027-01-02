// Renders an answer: paragraphs, **bold**, and [n] markers as highlighted numbers.
const TOKEN = /(\[\d+\]|\*\*[^*]+\*\*)/g

function Inline({ text, onCite }) {
  return text.split(TOKEN).map((part, i) => {
    const cite = part.match(/^\[(\d+)\]$/)
    if (cite) {
      const n = Number(cite[1])
      return (
        <button key={i} type="button" onClick={() => onCite(n)} aria-label={`Show source ${n}`} className="cite">
          {n}
        </button>
      )
    }
    const bold = part.match(/^\*\*([^*]+)\*\*$/)
    if (bold) return <strong key={i} className="font-[650]">{bold[1]}</strong>
    return part
  })
}

export default function AnswerText({ text, onCite }) {
  return (
    <div className="prose answer-text space-y-4">
      {text.split(/\n{2,}/).map((para, i) => (
        <p key={i} className="whitespace-pre-line">
          <Inline text={para} onCite={onCite} />
        </p>
      ))}
    </div>
  )
}
