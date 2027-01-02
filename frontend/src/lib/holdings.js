// The user's list of holdings. Kept in this browser only; the server never stores it.
const KEY = 'oracle_holdings'

export function loadHoldings() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY))
    return Array.isArray(saved) ? saved.filter((h) => typeof h?.company === 'string') : []
  } catch {
    return []
  }
}

export function saveHoldings(rows) {
  try {
    localStorage.setItem(KEY, JSON.stringify(rows))
  } catch {
    // Private browsing: the list just isn't remembered.
  }
}
