import { useRef, useState } from 'react'
import { addDocument, deleteDocument } from '../services/api'
import { BUTTON } from '../lib/styles'

const MAX_MB = 25

// The user's own PDFs. `order-last` and `w-full` put the open panel below the row of buttons.
export default function Documents({ sessionId, documents, reload, disabled }) {
  const [open, setOpen] = useState(false)
  const [reading, setReading] = useState('')
  const [error, setError] = useState('')
  const [confirming, setConfirming] = useState(null)
  const fileRef = useRef(null)

  const run = async (work) => {
    setError('')
    try {
      await work()
      await reload()
    } catch (e) {
      setError(e.message)
    }
  }

  const add = async (file) => {
    if (!file) return
    if (file.size > MAX_MB * 1024 * 1024) return setError(`The file must be at most ${MAX_MB} MB.`)
    setReading(file.name)
    await run(() => addDocument(sessionId, file))
    setReading('')
  }

  const remove = (id) => {
    if (confirming !== id) return setConfirming(id)
    setConfirming(null)
    run(() => deleteDocument(sessionId, id))
  }

  const toggle = () => {
    setOpen(!open)
    if (!open) run(async () => {})
  }

  return (
    <>
      <button type="button" className={BUTTON} aria-expanded={open} onClick={toggle}>
        My documents{documents.length > 0 && ` (${documents.length})`}
      </button>
      {open && (
        <div className="order-last w-full rounded-lg border border-slate-800 bg-slate-900/50 p-3 text-sm">
          {error && (
            <p role="alert" className="pb-2 text-rose-300">
              {error}
            </p>
          )}
          {documents.length === 0 && !reading && (
            <p className="pb-2 text-slate-400">
              Add a PDF, such as a company&apos;s annual report, then ask about it or how an investor would see it.
            </p>
          )}
          <ul>
            {documents.map((d) => (
              <li key={d.doc_id} className="flex items-center gap-2 py-1">
                <span className="min-w-0 flex-1 truncate text-slate-300">{d.title}</span>
                <span className="shrink-0 text-xs text-slate-500">
                  {d.pages} {d.pages === 1 ? 'page' : 'pages'}
                </span>
                <button
                  type="button"
                  disabled={disabled || Boolean(reading)}
                  aria-label={`${confirming === d.doc_id ? 'Confirm removing' : 'Remove'} ${d.title}`}
                  onClick={() => remove(d.doc_id)}
                  className={`shrink-0 rounded px-2 py-1 text-xs disabled:opacity-40 ${
                    confirming === d.doc_id ? 'text-rose-300' : 'text-slate-500 hover:text-slate-300'
                  }`}
                >
                  {confirming === d.doc_id ? 'Remove?' : 'Remove'}
                </button>
              </li>
            ))}
          </ul>
          <input
            ref={fileRef}
            type="file"
            accept="application/pdf,.pdf"
            className="hidden"
            aria-label="PDF to add"
            onChange={(e) => {
              add(e.target.files[0])
              e.target.value = '' // so the same file can be picked again
            }}
          />
          {reading ? (
            <p role="status" className="animate-pulse py-1 text-slate-400">
              Reading {reading}… Long reports take a minute or two.
            </p>
          ) : (
            <button type="button" disabled={disabled} className={`${BUTTON} mt-1`} onClick={() => fileRef.current.click()}>
              Add a PDF
            </button>
          )}
          <p className="pt-2 text-xs text-slate-500">
            Only this browser can see them. Passages that match your question are sent to the AI service that writes the
            answers, so don&apos;t add anything confidential. Scanned PDFs can&apos;t be read.
          </p>
        </div>
      )}
    </>
  )
}
