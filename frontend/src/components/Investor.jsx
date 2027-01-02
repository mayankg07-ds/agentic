import { cloth } from '../lib/investors'

// A name with a slip of the same cloth as their book. `id` is empty for anyone who isn't an investor.
export default function Investor({ id, name, note, as: Tag = 'p' }) {
  return (
    <Tag className="flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
      {id && <span aria-hidden="true" className="h-3.5 w-2 translate-y-px rounded-[1px]" style={{ background: cloth(id) }} />}
      <span className="font-semibold">{name}</span>
      {note && <span className="text-sm text-soft">{note}</span>}
    </Tag>
  )
}
