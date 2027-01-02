import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/besley'
import '@fontsource-variable/libre-franklin'
import './index.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
