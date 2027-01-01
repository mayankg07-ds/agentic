// Centralized Axios service layer — all backend calls live here.
// Endpoints follow API_CONTRACT.md; add functions as checkpoints land.
import axios from 'axios'

const api = axios.create({
  // Relative paths — Vite dev server proxies /api and /health to :8000
  timeout: 60000,
})

// --- Health ---
export const getHealth = () => api.get('/health').then((r) => r.data)
export const getComponentHealth = () =>
  api.get('/health/components').then((r) => r.data)

// --- Chat ---
// The backend streams one JSON object per line: {type: 'step'} while the agent works,
// then {type: 'result'} or {type: 'error'}. Calls onStep for each step and returns the
// result's data, or throws a readable Error. Uses fetch: axios can't read a stream.
const CHAT_TIMEOUT = 150000

export const streamChat = async (query, persona, sessionId, onStep) => {
  const abort = new AbortController()
  const timer = setTimeout(() => abort.abort(), CHAT_TIMEOUT)
  try {
    const r = await fetch('/api/v1/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, persona, session_id: sessionId }),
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
        if (event.type === 'step') onStep(event)
        else if (event.type === 'result') return event.data
        else throw new Error(event.error.message)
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

// --- Personas (Checkpoint 4) ---
export const getPersonas = () => api.get('/api/v1/personas').then((r) => r.data.data)

// --- Market (Checkpoint 5) ---
export const getQuote = (symbol) =>
  api.get(`/api/v1/market/quote/${symbol}`).then((r) => r.data)

export default api
