// One anonymous id per browser; scopes the user's uploaded docs on the backend.
export function getSessionId() {
  try {
    let id = localStorage.getItem('oracle_session')
    if (!id) {
      id = crypto.randomUUID()
      localStorage.setItem('oracle_session', id)
    }
    return id
  } catch {
    return null
  }
}
