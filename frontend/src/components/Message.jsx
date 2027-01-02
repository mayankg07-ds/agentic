import AnswerCard from './AnswerCard'
import { ErrorNote } from './Notes'
import { FinishedTrace } from './Trace'

const ROUTED = {
  name: 'chosen because you named them',
  topic: 'chosen to match your question',
  conversation: 'continuing with the same investor',
}

export default function Message({ m }) {
  if (m.role === 'user')
    return (
      <h3 className="question max-w-[40ch] scroll-mt-6 font-book text-2xl font-semibold leading-snug break-words text-balance">{m.text}</h3>
    )
  if (m.error) return <ErrorNote text={m.error} />
  const own = m.data.from_document // what the user's document says, not any investor's view
  return (
    <AnswerCard
      d={m.data}
      id={own ? undefined : m.data.persona}
      title={own ? 'Your document' : m.data.persona_name}
      note={own ? undefined : ROUTED[m.data.routed_by]}
    >
      {m.data.question && <p className="mt-3 max-w-[68ch] text-sm text-soft">Understood as: {m.data.question}</p>}
      {m.data.conversation_id === null && !m.data.demo && (
        <p className="mt-3 text-sm text-soft">This answer couldn&apos;t be saved to your past chats.</p>
      )}
      <FinishedTrace steps={m.data.trace} />
    </AnswerCard>
  )
}
