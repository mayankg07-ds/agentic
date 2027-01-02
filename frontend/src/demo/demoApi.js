// Stands in for services/api.js during the demo, with the same function names and results.
import data from './data.json'

export const recorded = data.recorded

const wait = (ms) => new Promise((r) => setTimeout(r, ms))
const none = (what) => new Error(`The demo only has saved answers. ${what}, or leave the demo to use your own.`)

// Replays a saved stream at a pace that can be followed.
const replay = async (events, onEvent) => {
  if (!events) throw none('Pick one of the suggested questions')
  for (const e of events) {
    await wait(e.type === 'step' ? 650 : 400)
    if (e.type === 'result') return { ...e.data, demo: true }
    onEvent(e)
  }
}

export const getPersonas = async () => data.personas
export const getConversations = async () => []
export const getDocuments = async () => data.documents
export const addDocument = async () => {
  throw new Error('Adding files is turned off in the demo. Leave the demo to add your own.')
}
export const deleteDocument = addDocument

export const streamChat = (query, _persona, _ids, onStep) => replay(data.chat[query], onStep)
export const streamCompare = (question, _ids, { onStep, onAnswer }) =>
  replay(data.compare[question], (e) => (e.type === 'answer' ? onAnswer(e.data) : onStep(e)))
export const streamDebate = (topic, _a, _b, { onStep, onTurn }) =>
  replay(data.debate[topic], (e) => (e.type === 'turn' ? onTurn(e.data) : onStep(e)))

const find = (company) => {
  const want = company.trim().toLowerCase()
  return data.portfolio.holdings.find(
    (h) => h.symbol.toLowerCase() === want || h.symbol.toLowerCase().split('.')[0] === want || h.name.toLowerCase().includes(want),
  )
}

export const getChecklist = async (company, persona) => {
  await wait(500)
  const h = find(company)
  if (!h) throw none(`Try ${data.portfolio.holdings.map((x) => x.name).join(', ')}`)
  return data.checklist[`${h.symbol}/${persona}`]
}

export const checkPortfolio = async (list) => {
  await wait(900)
  const known = list.filter((h) => find(h.company)).map((h) => ({ saved: find(h.company), shares: h.shares }))
  const worth = known.map(({ saved, shares }) => (shares ? (saved.weight_pct / saved.shares) * shares : null))
  const total = worth.includes(null) ? null : worth.reduce((a, b) => a + b, 0)
  const sum = (id, key) => known.reduce((n, { saved }) => n + saved.checks[id][key], 0)
  return {
    ...data.portfolio,
    holdings: known.map(({ saved, shares }, i) => ({
      ...saved,
      shares,
      weight_pct: total ? Math.round((worth[i] / total) * 1000) / 10 : null,
    })),
    investors: data.portfolio.investors.map((i) => ({ ...i, met: sum(i.id, 'met'), measured: sum(i.id, 'measured') })),
    failed: list
      .filter((h) => !find(h.company))
      .map((h) => ({ company: h.company, message: `The demo has no saved figures for ${h.company}.` })),
    why_no_weights: total ? null : 'Enter the number of shares for every holding to see how much each one makes up.',
  }
}
