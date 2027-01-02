const KIND = { textbook: 'Textbook', upload: 'Your document' }

// The quoted words marked in the passage, allowing for line breaks in the PDF text.
export function Passage({ text, quote }) {
  const found =
    quote && text.match(new RegExp(quote.trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('\\s+'), 'i'))
  if (!found) return text
  return (
    <>
      {text.slice(0, found.index)}
      <mark>{found[0]}</mark>
      {text.slice(found.index + found[0].length)}
    </>
  )
}

// The sources as notes, numbered like the marks in the text. `brief` leaves out the preview lines.
export default function Sources({ citations, openIdx, setOpenIdx, refs, brief }) {
  if (!citations.length) return null
  return (
    <ol aria-label="Sources" className={brief ? 'space-y-1.5' : 'space-y-4'}>
      {citations.map((c, i) => {
        const n = i + 1
        const open = openIdx === n
        const table = c.passage.includes('|') && c.passage.includes('---')
        return (
          <li key={c.chunk_id} ref={(el) => (refs.current[n] = el)} className="scroll-mb-32 scroll-mt-6">
            <button
              type="button"
              aria-expanded={open}
              onClick={() => setOpenIdx(open ? null : n)}
              className="group flex w-full items-baseline gap-2.5 py-0.5 text-left text-sm"
            >
              <span className={`min-w-5 rounded-[2px] px-1 text-center text-xs font-[650] ${open ? 'bg-ink text-marker' : 'bg-marker'}`}>{n}</span>
              <span className="min-w-0 group-hover:underline">
                <span className="font-semibold">{c.book}</span>
                {c.page && <span className="text-soft">, PDF page {c.page}</span>}
                {KIND[c.kind] && <span className="block text-soft">{KIND[c.kind]}</span>}
              </span>
            </button>
            {(open || !brief) && (
              <p
                className={`ml-[30px] mt-1 whitespace-pre-wrap break-words text-sm leading-relaxed ${
                  open ? `max-h-80 overflow-auto ${table ? 'font-mono text-xs' : ''}` : 'line-clamp-3 text-soft'
                }`}
              >
                {c.passage}
              </p>
            )}
          </li>
        )
      })}
    </ol>
  )
}
