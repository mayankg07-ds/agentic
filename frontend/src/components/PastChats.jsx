import { useState } from 'react'
import { deleteConversation, getConversations } from '../services/api'

const when = (iso) => new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
const BUTTON =
  'rounded-lg border border-slate-800 px-3 py-1.5 text-xs text-slate-300 hover:border-emerald-500/50 disabled:opacity-40 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400'

// New chat, plus a list of earlier chats that is loaded each time it is opened.
export default function PastChats({ sessionId, currentId, canStart, disabled, onNew, onOpen }) {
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
    <div className="pt-3">
      <div className="flex gap-2">
        {canStart && (
          <button type="button" className={BUTTON} disabled={disabled} onClick={onNew}>
            New chat
          </button>
        )}
        <button type="button" className={BUTTON} disabled={disabled} aria-expanded={open} onClick={toggle}>
          Past chats
        </button>
      </div>
      {open && (
        <div className="mt-2 rounded-lg border border-slate-800 bg-slate-900/50 p-2 text-sm">
          {error && (
            <p role="alert" className="p-2 text-rose-300">
              {error}
            </p>
          )}
          {!chats && !error && <p className="p-2 text-slate-500">Loading…</p>}
          {chats?.length === 0 && <p className="p-2 text-slate-500">No past chats yet.</p>}
          {chats?.length > 0 && (
            <ul className="max-h-72 overflow-y-auto">
              {chats.map((c) => (
                <li key={c.id} className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={disabled}
                    onClick={() => choose(c.id)}
                    className="min-w-0 flex-1 truncate rounded px-2 py-2 text-left text-slate-300 hover:bg-slate-800"
                  >
                    {c.title}
                    {c.id === currentId && <span className="text-emerald-400"> (open)</span>}
                  </button>
                  <span className="shrink-0 text-xs text-slate-500">{when(c.updated_at)}</span>
                  <button
                    type="button"
                    disabled={disabled}
                    aria-label={`${confirming === c.id ? 'Confirm deleting' : 'Delete'} ${c.title}`}
                    onClick={() => remove(c.id)}
                    className={`shrink-0 rounded px-2 py-2 text-xs ${
                      confirming === c.id ? 'text-rose-300' : 'text-slate-500 hover:text-slate-300'
                    }`}
                  >
                    {confirming === c.id ? 'Delete?' : 'Delete'}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <p className="px-2 pt-2 text-xs text-slate-600">Saved for this browser only. There are no accounts.</p>
        </div>
      )}
    </div>
  )
}
