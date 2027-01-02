import { useState } from 'react'
import { deleteConversation, getConversations } from '../services/api'

const when = (iso) => new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })

// New chat, plus a list of earlier chats that is loaded each time it is opened.
// `children` are further buttons for the same row.
export default function PastChats({ sessionId, currentId, canStart, disabled, onNew, onOpen, children }) {
  const [open, setOpen] = useState(false)
  const [chats, setChats] = useState(null)
  const [error, setError] = useState('')
  const [confirming, setConfirming] = useState(null)

  const toggle = () => {
    setOpen(!open)
    if (open) return
    setChats(null)
    setError('')
    setConfirming(null)
    getConversations(sessionId).then(setChats).catch((e) => setError(e.message))
  }

  const choose = async (id) => {
    setError('')
    try {
      await onOpen(id)
      setOpen(false)
    } catch (e) {
      setError(e.message)
    }
  }

  const remove = async (id) => {
    if (confirming !== id) return setConfirming(id)
    setError('')
    try {
      await deleteConversation(sessionId, id)
      setChats((all) => all.filter((c) => c.id !== id))
      if (id === currentId) onNew()
    } catch (e) {
      setError(e.message)
    }
    setConfirming(null)
  }

  return (
    <div className="flex flex-wrap items-baseline gap-x-6 gap-y-2 text-sm">
      {canStart && (
        <button type="button" className="link py-1" disabled={disabled} onClick={onNew}>
          New chat
        </button>
      )}
      <button type="button" className="link py-1" disabled={disabled} aria-expanded={open} onClick={toggle}>
        Past chats
      </button>
      {children}
      {open && (
        <div className="order-last mr-[max(0px,calc(100%-42rem))] w-full rounded-[3px] bg-[#eaf0e7] p-4">
          {error && (
            <p role="alert" className="pb-2 text-fail">
              {error}
            </p>
          )}
          {!chats && !error && <p>Loading…</p>}
          {chats?.length === 0 && <p>No past chats yet. They appear here after your first question.</p>}
          {chats?.length > 0 && (
            <ul className="max-h-72 overflow-y-auto">
              {chats.map((c) => (
                <li key={c.id} className="flex items-center gap-3">
                  <button
                    type="button"
                    disabled={disabled}
                    onClick={() => choose(c.id)}
                    className="min-w-0 flex-1 truncate py-2 text-left font-medium hover:underline"
                  >
                    {c.title}
                    {c.id === currentId && <span className="font-normal text-soft"> (open)</span>}
                  </button>
                  <span className="shrink-0 text-soft">{when(c.updated_at)}</span>
                  <button
                    type="button"
                    disabled={disabled}
                    aria-label={`${confirming === c.id ? 'Confirm deleting' : 'Delete'} ${c.title}`}
                    onClick={() => remove(c.id)}
                    className={`shrink-0 py-2 hover:underline ${confirming === c.id ? 'font-semibold text-fail' : 'text-soft'}`}
                  >
                    {confirming === c.id ? 'Delete?' : 'Delete'}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <p className="pt-2 text-soft">Saved for this browser only. There are no accounts.</p>
        </div>
      )}
    </div>
  )
}
