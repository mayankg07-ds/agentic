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

// --- Chat (Checkpoint 3) ---
// Backend wraps everything in {success, data, error}. Unwrap it and throw a
// readable Error on failure so the UI only deals with `data` or an exception.
export const sendChat = async (query, persona = 'auto', sessionId = null) => {
  try {
    const r = await api.post('/api/v1/chat', {
      query,
      persona,
      session_id: sessionId,
    })
    return r.data.data
  } catch (e) {
    const env = e.response?.data
    if (env?.error?.message) throw new Error(env.error.message)
    if (e.response?.status === 422) throw new Error('Please type a question.')
    if (e.code === 'ECONNABORTED') throw new Error('The request timed out.')
    throw new Error(e.message || 'Request failed')
  }
}

// --- Personas (Checkpoint 4) ---
export const getPersonas = () => api.get('/api/v1/personas').then((r) => r.data.data)

// --- Market (Checkpoint 5) ---
export const getQuote = (symbol) =>
  api.get(`/api/v1/market/quote/${symbol}`).then((r) => r.data)

export default api
