// Saves real answers for the demo, so it works without the backend:
//   node scripts/record-demo.mjs path/to/sample-report.pdf           # only what isn't saved yet
//   node scripts/record-demo.mjs path/to/sample-report.pdf --fresh   # everything again
// Needs the backend on :8000. Writes src/demo/data.json. Passages from books are cut to a short
// excerpt around what was cited, because the file is public.
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { basename } from 'node:path'
import { ASK, ASK_DOCUMENT, COMPARE, DEBATE, HOLDINGS } from '../src/demo/questions.js'

const API = process.env.API || 'http://localhost:8000'
const LONGEST = 420
const session = `demo-recording-${crypto.randomUUID()}`
const H = { 'X-Session-Id': session }

const call = async (path, options) => {
  const r = await fetch(API + path, options)
  const body = await r.json()
  if (!r.ok) throw new Error(`${path}: ${JSON.stringify(body)}`)
  return body.data
}
const post = (path, body) =>
  call(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

// Every line of a streamed reply, as the page would receive it.
const stream = async (path, body) => {
  const r = await fetch(API + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const events = (await r.text()).split('\n').filter((l) => l.trim()).map((l) => JSON.parse(l))
  const last = events.at(-1)
  if (last.type !== 'result') throw new Error(`${path}: ${JSON.stringify(last)}`)
  console.log('  saved', path, (body.query || body.question || body.topic).slice(0, 60))
  return events
}

const words = (s) => new Set(s.toLowerCase().match(/[a-z]{5,}|\d+(?:[.,]\d+)*/g) || [])

// The stretch of the passage that shares most words with what was said about it.
const excerpt = (passage, about) => {
  if (passage.length <= LONGEST) return passage
  const want = words(about)
  const starts = [0, ...[...passage.matchAll(/[.!?]["”’]?\s+(?=[A-Z“"])/g)].map((m) => m.index + m[0].length)]
  let best = [-1, 0]
  for (const at of starts) {
    // A shared figure says more than a shared word.
    const score = [...words(passage.slice(at, at + LONGEST))].reduce((n, w) => n + (want.has(w) ? (/\d/.test(w) ? 3 : 1) : 0), 0)
    if (score > best[0]) best = [score, at]
  }
  const cut = passage.slice(best[1], best[1] + LONGEST)
  return `${best[1] ? '… ' : ''}${cut.slice(0, cut.lastIndexOf(' '))} …`
}

const shorten = (x) => {
  if (Array.isArray(x)) return x.map(shorten)
  if (!x || typeof x !== 'object') return x
  const out = {}
  for (const [k, v] of Object.entries(x)) {
    if (k === 'contexts') continue
    if (k === 'citations' && v) {
      out[k] = v.map((c, i) => {
        if (c.kind === 'market' || c.kind === 'upload') return c
        const said = (x.answer || '').split(/\n+/).filter((s) => s.includes(`[${i + 1}]`)).join(' ').replace(/\[\d+\]/g, '')
        return { ...c, passage: excerpt(c.passage, said) }
      })
    } else if (k === 'citation' && v) out[k] = { ...v, passage: excerpt(v.passage, x.quote) }
    else out[k] = shorten(v)
  }
  return out
}

const OUT = new URL('../src/demo/data.json', import.meta.url)
const old = !process.argv.includes('--fresh') && existsSync(OUT) ? JSON.parse(readFileSync(OUT)) : {}
const data = { recorded: new Date().toISOString().slice(0, 10), chat: {}, compare: {}, debate: {}, checklist: {} }
data.personas = await call('/api/v1/personas')

for (const [q, persona] of ASK) data.chat[q] = old.chat?.[q] || (await stream('/api/v1/chat/stream', { query: q, persona }))

const askDocument = async () => {
  const pdf = process.argv[2]
  const form = new FormData()
  form.append('file', new Blob([readFileSync(pdf)], { type: 'application/pdf' }), basename(pdf))
  const doc = await call('/api/v1/documents', { method: 'POST', headers: H, body: form })
  data.documents = [{ doc_id: doc.doc_id, title: doc.title, pages: doc.pages }]
  try {
    for (const [q, persona] of ASK_DOCUMENT) {
      const events = await stream('/api/v1/chat/stream', { query: q, persona, session_id: session })
      data.chat[q] = events
      const id = events.at(-1).data.conversation_id
      if (id) await call(`/api/v1/conversations/${id}`, { method: 'DELETE', headers: H })
    }
  } finally {
    await call(`/api/v1/documents/${doc.doc_id}`, { method: 'DELETE', headers: H })
  }
}
if (ASK_DOCUMENT.every(([q]) => old.chat?.[q])) {
  data.documents = old.documents
  for (const [q] of ASK_DOCUMENT) data.chat[q] = old.chat[q]
} else await askDocument()

for (const [question, personas] of COMPARE)
  data.compare[question] = old.compare?.[question] || (await stream('/api/v1/compare/stream', { question, personas }))
for (const [topic, a, b] of DEBATE)
  data.debate[topic] = old.debate?.[topic] || (await stream('/api/v1/debate/stream', { topic, persona_a: a, persona_b: b }))

// Figures always belong together, so these are fetched again each time.
data.portfolio = await post('/api/v1/portfolio', { holdings: HOLDINGS })
for (const h of data.portfolio.holdings)
  for (const i of data.portfolio.investors) {
    data.checklist[`${h.symbol}/${i.id}`] = await post('/api/v1/checklist', { company: h.symbol, persona: i.id })
  }
console.log('  saved', Object.keys(data.checklist).length, 'checklists')

const text = JSON.stringify(shorten(data))
writeFileSync(OUT, text)
console.log(`src/demo/data.json: ${Math.round(text.length / 1024)} KB`)
