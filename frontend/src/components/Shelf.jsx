import { cloth, tall, thick } from '../lib/investors'

// The investors as books. `picked` are the ids standing up; `choose` adds a blank book first
// that leaves the choice to the app.
export default function Shelf({ personas, picked, onPick, disabled, label, choose, allowed = () => true, full }) {
  const book = (id, name, style, { off, title, blank } = {}) => (
    <button
      key={id}
      type="button"
      className={`book ${blank ? 'book-blank' : ''}`}
      style={style}
      aria-pressed={picked.includes(id)}
      disabled={disabled || off || (full && !picked.includes(id))}
      title={title}
      onClick={() => onPick(id)}
    >
      <span>{name}</span>
    </button>
  )
  return (
    <div role="group" aria-label={label} className="shelf">
      {choose && book('auto', 'Choose for me', { '--cloth': '#f4f7f0', '--thick': '50px', '--tall': '196px' }, { blank: true })}
      {personas.map((p) =>
        book(
          p.id,
          p.name,
          { '--cloth': cloth(p.id), '--thick': `${thick(p.source_books.length)}px`, '--tall': `${tall(p.id)}px` },
          {
            off: !p.available || !allowed(p),
            title: p.available ? p.philosophy : `${p.name}'s books haven't been added yet`,
          },
        ),
      )}
    </div>
  )
}

// The top of each page: what it is for, and the shelf standing on the sheet below.
export function Desk({ title, children, shelf }) {
  return (
    <div className="grid items-end gap-x-9 gap-y-4 px-4 pt-5 sm:px-10 lg:grid-cols-[auto_minmax(0,1fr)]">
      <div className="pb-1 lg:order-2 lg:pb-7">
        <h2 className="max-w-[24ch] font-book text-[1.6rem] font-semibold leading-tight text-balance sm:text-[2rem]">{title}</h2>
        <div className="mt-2 max-w-[56ch] leading-relaxed text-soft">{children}</div>
      </div>
      {shelf}
    </div>
  )
}
