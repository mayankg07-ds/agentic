// Questions to start from. Each is [text, detail or nothing, what to do].
export default function Examples({ title, items }) {
  return (
    <div>
      <p className="mb-3 text-soft">{title}</p>
      <ul className="space-y-3">
        {items.map(([text, detail, run]) => (
          <li key={text}>
            <button type="button" className="link font-book text-lg leading-snug" onClick={run}>
              {text}
            </button>
            {detail && <p className="mt-0.5 text-sm text-soft">{detail}</p>}
          </li>
        ))}
      </ul>
    </div>
  )
}
