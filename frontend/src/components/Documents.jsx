import { useRef, useState } from 'react'
import { addDocument, deleteDocument } from '../services/api'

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
      <button type="button" className="documents-button link py-1" aria-expanded={open} onClick={toggle}>
        My documents{documents.length > 0 && ` (${documents.length})`}
      </button>
      {open && (
        <div className="order-last mr-[max(0px,calc(100%-42rem))] w-full rounded-[3px] bg-[#eaf0e7] p-4">
          {error && (
            <p role="alert" className="pb-2 text-fail">
              {error}
            </p>
          )}
          {documents.length === 0 && !reading && (
            <p className="pb-3">
              Add a PDF, such as a company&apos;s annual report, then ask about it or how an investor would see it.
            </p>
          )}
          <ul>
            {documents.map((d) => (
              <li key={d.doc_id} className="flex items-center gap-3">
                <span className="min-w-0 flex-1 truncate py-2 font-medium">{d.title}</span>
                <span className="shrink-0 text-soft">
                  {d.pages} {d.pages === 1 ? 'page' : 'pages'}
                </span>
                <button
                  type="button"
                  disabled={disabled || Boolean(reading)}
                  aria-label={`${confirming === d.doc_id ? 'Confirm removing' : 'Remove'} ${d.title}`}
                  onClick={() => remove(d.doc_id)}
                  className={`shrink-0 py-2 hover:underline disabled:opacity-40 ${
                    confirming === d.doc_id ? 'font-semibold text-fail' : 'text-soft'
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
            <p role="status" className="reading px-1">
              Reading {reading}… Long reports take a minute or two.
            </p>
          ) : (
            <button type="button" disabled={disabled} className="btn mt-2 !px-4 !py-2" onClick={() => fileRef.current.click()}>
              Add a PDF
            </button>
          )}
          <p className="pt-3 text-soft">
            Only this browser can see them. Passages that match your question are sent to the AI service that writes the
            answers, so don&apos;t add anything confidential. Scanned PDFs can&apos;t be read.
          </p>
        </div>
      )}
    </>
  )
}
