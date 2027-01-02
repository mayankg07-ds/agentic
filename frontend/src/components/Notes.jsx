// Small shared messages.
export function ErrorNote({ text }) {
  return (
    <p role="alert" className="max-w-[68ch] rounded-[3px] bg-[#f8e3e1] px-4 py-3 text-fail">
      {text}
    </p>
  )
}
