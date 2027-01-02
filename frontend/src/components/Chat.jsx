import { useCallback, useEffect, useRef, useState } from 'react'
import { getConversation, getDocuments, getPersonas, streamChat } from '../services/api'
import { getSessionId } from '../lib/session'
import Documents from './Documents'
import Message from './Message'
import PastChats from './PastChats'
import PersonaPicker from './PersonaPicker'
import { LiveTrace } from './Trace'

const ABOUT_DOCUMENT = [
  'How does the company in my document look by Buffett\'s standards?',
  'How much debt is there in my document?',
]

const EXAMPLES = {
  auto: [
    'How does ITC look today by Buffett\'s standards?',
    'What is second-level thinking?',
    'How does risk parity work?',
  ],
  buffett: [
    'How does insurance float benefit Berkshire?',
    'What are owner earnings?',
    'When do stock buybacks make sense?',
  ],
  marks: [
    'What is second-level thinking?',
    'Is risk the same thing as volatility?',
    'What are the warning signs of a bubble?',
  ],
  ackman: [
    'Why did Pershing Square invest in Universal Music Group?',
    'How were interest rate hedges used?',
    'How does engaging with management create value?',
  ],
  dalio: [
    'How does risk parity work?',
    'Which assets do well when inflation rises?',
    'How do you build a portfolio that needs no forecasts?',
  ],
  lynch: [
    'How can an ordinary person find a tenbagger?',
    'What should I be able to say before buying a stock?',
    'What is diworseification?',
  ],
  graham: [
    "What tests should a defensive investor's stock pass?",
    'How should I split my money between bonds and stocks?',
    'Why does a margin of safety matter?',
  ],
}

export default function Chat() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [steps, setSteps] = useState([])
  const [personas, setPersonas] = useState([])
  const [persona, setPersona] = useState('auto')
  const endRef = useRef(null)
  const [sessionId] = useState(getSessionId)
  const [conversationId, setConversationId] = useState(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, steps, busy])

  // If this fails the picker just shows Auto; the header already reports an offline backend.
  useEffect(() => {
    getPersonas().then(setPersonas).catch(() => {})
  }, [])

  const ask = async (text) => {
    const q = text.trim()
    if (!q || busy) return
    setInput('')
    setSteps([])
    setBusy(true)
    setMessages((m) => [...m, { role: 'user', text: q }])
    try {
      const data = await streamChat(q, persona, { sessionId, conversationId }, (s) => setSteps((all) => [...all, s]))
      // Null when it could not be saved: keep the id, so later turns still join this chat.
      if (data.conversation_id) setConversationId(data.conversation_id)
      setMessages((m) => [...m, { role: 'assistant', data }])
    } catch (e) {
      setMessages((m) => [...m, { role: 'assistant', error: e.message }])
    } finally {
      setBusy(false)
    }
  }

  const [documents, setDocuments] = useState([])
  const loadDocuments = useCallback(() => getDocuments(sessionId).then(setDocuments), [sessionId])
  useEffect(() => {
    if (sessionId) loadDocuments().catch(() => {}) // shown when the panel is used
  }, [sessionId, loadDocuments])

  const startNew = () => {
    setMessages([])
    setConversationId(null)
  }

  const openPast = async (id) => {
    const chat = await getConversation(sessionId, id)
    setMessages(
      chat.turns.flatMap((t) => [
        { role: 'user', text: t.question },
        { role: 'assistant', data: t.data },
      ]),
    )
    setConversationId(chat.id)
  }

  return (
    <div className="flex flex-1 flex-col">
      <PersonaPicker personas={personas} value={persona} onChange={setPersona} disabled={busy} />
      {sessionId && (
        <PastChats
          sessionId={sessionId}
          currentId={conversationId}
          canStart={messages.length > 0}
          disabled={busy}
          onNew={startNew}
          onOpen={openPast}
        >
          <Documents sessionId={sessionId} documents={documents} reload={loadDocuments} disabled={busy} />
        </PastChats>
      )}
      <div className="flex-1 space-y-4 pb-6 pt-4">
        {messages.length === 0 && (
          <div className="pt-2">
            <p className="mb-3 text-sm text-slate-400">Try a question:</p>
            <div className="flex flex-col gap-2">
              {[...(documents.length ? ABOUT_DOCUMENT : []), ...(EXAMPLES[persona] || EXAMPLES.auto)].map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => ask(q)}
                  className="rounded-lg border border-slate-800 bg-slate-900/50 px-4 py-2.5 text-left text-sm text-slate-300 hover:border-emerald-500/50"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m, i) => (
          <Message key={i} m={m} />
        ))}
        {busy && <LiveTrace steps={steps} />}
        <div ref={endRef} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault()
          ask(input)
        }}
        className="sticky bottom-0 flex gap-2 bg-slate-950 pb-4 pt-2"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={messages.length ? 'Ask a follow-up…' : 'Ask about investing…'}
          maxLength={2000}
          disabled={busy}
          aria-label="Your question"
          className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={busy || !input.trim()}
          className="rounded-lg bg-emerald-500 px-5 py-2.5 font-medium text-slate-950 hover:bg-emerald-400 disabled:opacity-40"
        >
          Ask
        </button>
      </form>
    </div>
  )
}
