import Mark from './Mark'

// The agent's steps: live while it works, folded away once the answer is there.
function Steps({ steps, next }) {
  return (
    <ol className="space-y-2">
      {steps.map((s, i) => (
        <li key={i} className="flex gap-2.5">
          <span className="pt-0.5">
            <Mark status="pass" size={16} />
          </span>
          {s.text}
        </li>
      ))}
      {next && <li className="reading ml-[26px] px-1">{next}</li>}
    </ol>
  )
}

// What the agent is doing after each finished step.
const NEXT = {
  undefined: 'Choosing an investor…',
  understand: 'Choosing an investor…',
  route: 'Planning the research…',
  plan: 'Searching…',
  search: 'Writing the answer…',
  document: 'Writing the answer…',
  market: 'Writing the answer…',
  write: 'Checking the answer…',
  check: 'Finishing…',
  revise: 'Checking again…',
}

// `next` says what is happening now; by default it follows from the last chat step.
export function LiveTrace({ steps, next }) {
  return (
    <div role="status" className="live-trace max-w-[68ch]">
      <Steps steps={steps} next={next || NEXT[steps.at(-1)?.step] || 'Working…'} />
    </div>
  )
}

export function FinishedTrace({ steps }) {
  if (!steps?.length) return null
  return (
    <details className="mt-4 text-sm">
      <summary className="w-fit text-soft hover:underline">How this was answered, in {steps.length} steps</summary>
      <div className="mt-3">
        <Steps steps={steps} />
      </div>
    </details>
  )
}
