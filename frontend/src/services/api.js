// Centralized Axios service layer — all backend calls live here.
// Endpoints follow API_CONTRACT.md; add functions as checkpoints land.
import axios from 'axios'
import { isDemo } from '../demo/demoMode'

const api = axios.create({
  // Relative paths — Vite dev server proxies /api and /health to :8000
  timeout: 60000,
})

// During the demo, the function of the same name in demo/demoApi.js answers instead.
const orDemo = (name, live) => (...args) => (isDemo() ? import('../demo/demoApi').then((m) => m[name](...args)) : live(...args))

// --- Health ---
export const getComponentHealth = () =>
  api.get('/health/components').then((r) => r.data)

// --- Chat and debate ---
// The backend streams one JSON object per line: progress events while the agent works,
// then {type: 'result'} or {type: 'error'}. Passes progress to onEvent and returns the
// result's data, or throws a readable Error. Uses fetch: axios can't read a stream.
const streamPost = async (path, body, timeout, onEvent) => {
  const abort = new AbortController()
  const timer = setTimeout(() => abort.abort(), timeout)
  try {
    const r = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: abort.signal,
    })
    if (r.status === 422) throw new Error('Please type a question.')
    if (!r.ok) throw new Error(`The server returned an error (${r.status}). Is the backend running?`)

    const reader = r.body.pipeThrough(new TextDecoderStream()).getReader()
    let buffer = ''
    for (;;) {
      const { value, done } = await reader.read()
      buffer += value || ''
      const lines = buffer.split('\n')
      buffer = done ? '' : lines.pop()
      for (const line of lines) {
        if (!line.trim()) continue
        const event = JSON.parse(line)
        if (event.type === 'result') return event.data
        if (event.type === 'error') throw new Error(event.error.message)
        onEvent(event)
      }
      if (done) throw new Error('The connection closed before the answer arrived.')
    }
  } catch (e) {
    if (e.name === 'AbortError') throw new Error('The request timed out.', { cause: e })
    if (e instanceof TypeError) throw new Error("Can't reach the backend.", { cause: e })
    throw e
  } finally {
    clearTimeout(timer)
  }
}

export const streamChat = orDemo('streamChat', (query, persona, { sessionId, conversationId }, onStep) =>
  streamPost(
    '/api/v1/chat/stream',
    { query, persona, session_id: sessionId, conversation_id: conversationId },
    150000,
    onStep,
  ),
)

// Calls onTurn with each side's case or rebuttal as soon as it is ready.
export const streamDebate = orDemo('streamDebate', (topic, a, b, { onStep, onTurn }) =>
  streamPost('/api/v1/debate/stream', { topic, persona_a: a, persona_b: b }, 240000, (e) =>
    e.type === 'turn' ? onTurn(e.data) : onStep(e),
  ),
)

// Turns an axios failure into an Error with the backend's own message.
const readable = (e) => {
  throw new Error(
    e.response?.data?.error?.message ||
      (e.response ? `The server returned an error (${e.response.status}).` : "Can't reach the backend."),
    { cause: e },
  )
}

// --- The user's own PDFs (Checkpoint 7) ---
const documents = (method, sessionId, id = '', more = {}) =>
  api
    .request({ method, url: `/api/v1/documents${id && `/${id}`}`, headers: { 'X-Session-Id': sessionId }, ...more })
    .then((r) => r.data.data)
    .catch(readable)
export const getDocuments = orDemo('getDocuments', (sessionId) => documents('get', sessionId))
export const deleteDocument = orDemo('deleteDocument', (sessionId, id) => documents('delete', sessionId, id))
export const addDocument = orDemo('addDocument', (sessionId, file) => {
  const data = new FormData()
  data.append('file', file)
  return documents('post', sessionId, '', { data, timeout: 300000 }) // long reports take a minute or two
})

// --- Past chats (Checkpoint 7) ---
const conversations = (method, sessionId, id = '') =>
  api
    .request({ method, url: `/api/v1/conversations${id && `/${id}`}`, headers: { 'X-Session-Id': sessionId } })
    .then((r) => r.data.data)
    .catch(readable)
export const getConversations = orDemo('getConversations', (sessionId) => conversations('get', sessionId))
export const getConversation = (sessionId, id) => conversations('get', sessionId, id)
export const deleteConversation = (sessionId, id) => conversations('delete', sessionId, id)

// Calls onAnswer with each investor's answer as soon as it is ready.
export const streamCompare = orDemo('streamCompare', (question, personas, { onStep, onAnswer }) =>
  streamPost('/api/v1/compare/stream', { question, personas }, 150000, (e) =>
    e.type === 'answer' ? onAnswer(e.data) : onStep(e),
  ),
)

// --- Personas (Checkpoint 4) ---
export const getPersonas = orDemo('getPersonas', () => api.get('/api/v1/personas').then((r) => r.data.data))

// --- Checklist (Checkpoint 7) ---
export const getChecklist = orDemo('getChecklist', (company, persona) =>
  api
    .post('/api/v1/checklist', { company, persona })
    .then((r) => r.data.data)
    .catch(readable),
)

// --- Portfolio (Checkpoint 7) ---
export const checkPortfolio = orDemo('checkPortfolio', (holdings) =>
  api
    .post('/api/v1/portfolio', { holdings }, { timeout: 120000 })
    .then((r) => r.data.data)
    .catch(readable),
)

export default api
