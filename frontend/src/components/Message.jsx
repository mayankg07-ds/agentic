import AnswerCard from './AnswerCard'
import { FinishedTrace } from './Trace'

const ROUTED = {
  name: 'chosen because you named them',
  topic: 'chosen to match your question',
  conversation: 'continuing with the same investor',
}

export function ErrorNote({ text }) {
  return (
    <div role="alert" className="rounded-lg border border-rose-800 bg-rose-950/50 p-4 text-sm text-rose-300">
      {text}
    </div>
  )
}

export default function Message({ m }) {
  if (m.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-slate-800 px-4 py-2.5 text-slate-100">
          {m.text}
        </div>
      </div>
    )
  }
  if (m.error) return <ErrorNote text={m.error} />
  const own = m.data.from_document // what the user's document says, not any investor's view
  return (
    <AnswerCard
      d={m.data}
      title={own ? 'Your document' : m.data.persona_name}
      note={own ? undefined : ROUTED[m.data.routed_by]}
    >
      {m.data.question && <p className="mt-3 text-xs text-slate-500">Understood as: {m.data.question}</p>}
      {m.data.conversation_id === null && (
        <p className="mt-3 text-xs text-slate-500">This answer couldn't be saved to your past chats.</p>
      )}
      <FinishedTrace steps={m.data.trace} />
    </AnswerCard>
  )
}
