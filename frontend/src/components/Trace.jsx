// The agent's steps: live while it works, folded away once the answer is there.
function Steps({ steps, next }) {
  return (
    <ol className="space-y-1.5 text-sm">
      {steps.map((s, i) => (
        <li key={i} className="flex gap-2 text-slate-400">
          <span aria-hidden="true" className="text-emerald-400">✓</span>
          {s.text}
        </li>
      ))}
      {next && <li className="animate-pulse pl-5 text-slate-500">{next}</li>}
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
    <div role="status" className="rounded-2xl rounded-bl-sm border border-slate-800 bg-slate-900/40 p-4">
      <Steps steps={steps} next={next || NEXT[steps.at(-1)?.step] || 'Working…'} />
    </div>
  )
}

export function FinishedTrace({ steps }) {
  if (!steps?.length) return null
  return (
    <details className="mt-4 text-sm">
      <summary className="cursor-pointer text-xs text-slate-500 hover:text-slate-300">
        How this was answered ({steps.length} steps)
      </summary>
      <div className="mt-2 border-l border-slate-800 pl-3">
        <Steps steps={steps} />
      </div>
    </details>
  )
}
