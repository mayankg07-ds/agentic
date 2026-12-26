// "Auto" plus one button per investor. Investors whose books aren't indexed yet
// are shown but can't be picked.
const base =
  'rounded-full border px-3 py-1.5 text-sm transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400'

export default function PersonaPicker({ personas, value, onChange, disabled }) {
  const options = [
    { id: 'auto', name: 'Auto', philosophy: 'Picks the best investor for each question.', available: true },
    ...personas,
  ]
  const current = options.find((p) => p.id === value) || options[0]

  return (
    <div className="border-b border-slate-800 pb-3">
      <div role="group" aria-label="Who should answer?" className="flex flex-wrap gap-2">
        {options.map((p) => {
          const active = p.id === current.id
          return (
            <button
              key={p.id}
              type="button"
              aria-pressed={active}
              disabled={disabled || !p.available}
              title={p.available ? p.philosophy : `${p.name}'s books haven't been added yet`}
              onClick={() => onChange(p.id)}
              className={`${base} ${
                active
                  ? 'border-emerald-500 bg-emerald-500/15 text-emerald-300'
                  : p.available
                    ? 'border-slate-700 text-slate-300 hover:border-slate-500'
                    : 'cursor-not-allowed border-dashed border-slate-800 text-slate-600'
              }`}
            >
              {p.name}
            </button>
          )
        })}
      </div>
      <p className="mt-2 text-xs text-slate-500">{current.philosophy}</p>
    </div>
  )
}
