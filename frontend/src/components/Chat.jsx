import { useCallback, useEffect, useRef, useState } from 'react'
import { getConversation, getDocuments, streamChat } from '../services/api'
import { ASK, ASK_DOCUMENT } from '../demo/questions'
import { isDemo } from '../demo/demoMode'
import { getSessionId } from '../lib/session'
import Documents from './Documents'
import Examples from './Examples'
import Message from './Message'
import PastChats from './PastChats'
import Shelf, { Desk } from './Shelf'
import { LiveTrace } from './Trace'

const ABOUT_DOCUMENT = ASK_DOCUMENT.map(([q]) => q)

const EXAMPLES = {
  auto: [
    "Is Apple expensive by Graham's standards?",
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

export default function Chat({ personas, run }) {
  const demo = isDemo()
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [steps, setSteps] = useState([])
  const [persona, setPersona] = useState('auto')
  const lastQuestion = useRef(null)
  const [sessionId] = useState(getSessionId)
  const [conversationId, setConversationId] = useState(null)

  // Bring each new question to the top, so its answer is read from the start.
  const asked = messages.filter((m) => m.role === 'user').length
  useEffect(() => {
    if (asked) lastQuestion.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [asked])

  const ask = async (text, who = persona) => {
    const q = text.trim()
    if (!q || busy) return
    setInput('')
    setPersona(who)
    setSteps([])
    setBusy(true)
    setMessages((m) => [...m, { role: 'user', text: q }])
    try {
      const data = await streamChat(q, who, { sessionId, conversationId }, (s) => setSteps((all) => [...all, s]))
      // Null when it could not be saved: keep the id, so later turns still join this chat.
      if (data.conversation_id) setConversationId(data.conversation_id)
      setMessages((m) => [...m, { role: 'assistant', data }])
    } catch (e) {
      setMessages((m) => [...m, { role: 'assistant', error: e.message }])
    } finally {
      setBusy(false)
    }
  }

  // Something elsewhere, such as the tour, asked for this question.
  useEffect(() => {
    if (run) ask(run.question, 'auto')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run])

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

  const picked = personas.find((p) => p.id === persona)
  // In the demo, only questions with a saved answer. Those were asked with the choice left open.
  const suggestions = demo ? [...ASK, ...ASK_DOCUMENT].map(([q]) => q).filter((q) => !messages.some((m) => m.text === q)) : [...(documents.length ? ABOUT_DOCUMENT : []), ...EXAMPLES[persona]]

  return (
    <>
      <Desk
        title="Ask, and see the page it came from."
        shelf={<Shelf personas={personas} picked={[persona]} onPick={setPersona} disabled={busy} label="Who should answer?" choose />}
      >
        {picked ? (
          <p>
            <strong className="text-ink">{picked.name}</strong> will answer, from {picked.source_books.length}{' '}
            {picked.source_books.length === 1 ? 'text' : 'texts'}. {picked.philosophy}
          </p>
        ) : (
          <p>The best investor for your question will answer, using only what they wrote. Or take a book off the shelf yourself.</p>
        )}
      </Desk>
      <div className="sheet flex flex-col">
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
        <div className="flex-1 space-y-7 pb-10 pt-8">
          {messages.map((m, i) => (
            <div
              key={i}
              ref={m.role === 'user' ? lastQuestion : undefined}
              className={m.role === 'user' && i > 0 ? 'scroll-mt-4 border-t border-rule pt-9' : 'scroll-mt-4'}
            >
              <Message m={m} />
            </div>
          ))}
          {busy && <LiveTrace steps={steps} />}
          {!busy && (messages.length === 0 || (demo && suggestions.length > 0)) && (
            <div className={messages.length ? 'border-t border-rule pt-9' : ''}>
              <Examples
                title={messages.length ? 'More questions with saved answers' : 'Some questions to start with'}
                items={suggestions.map((q) => [q, null, () => ask(q, demo ? 'auto' : persona)])}
              />
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            ask(input)
          }}
          className="ask-box sticky bottom-0 -mx-1 flex gap-2 bg-sheet px-1 pb-4 pt-3"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={messages.length ? 'Ask a follow-up' : 'Ask about investing or a company'}
            maxLength={2000}
            disabled={busy}
            aria-label="Your question"
            className="field flex-1"
          />
          <button type="submit" disabled={busy || !input.trim()} className="btn">
            Ask
          </button>
        </form>
      </div>
    </>
  )
}
