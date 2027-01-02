// The demo: real answers saved earlier, so anyone can look around without the backend.
// Kept per tab, so it ends when the tab closes. A link ending in ?demo opens straight into it.
const KEY = 'oracle_demo'
let on = false

try {
  on = new URLSearchParams(location.search).has('demo') || sessionStorage.getItem(KEY) === '1'
  if (on) sessionStorage.setItem(KEY, '1')
} catch {
  // No storage: the demo still works until the page is reloaded.
}

export const isDemo = () => on

const remember = () => {
  try {
    if (on) sessionStorage.setItem(KEY, '1')
    else sessionStorage.removeItem(KEY)
  } catch {
    // as above
  }
}

export function enterDemo() {
  on = true
  remember()
}

export function leaveDemo() {
  on = false
  remember()
  if (new URLSearchParams(location.search).has('demo')) history.replaceState(null, '', location.pathname)
}
