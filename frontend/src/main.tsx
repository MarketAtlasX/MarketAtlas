import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { ThemeProvider } from './context/ThemeContext'
import { AuthProvider } from './context/AuthContext'
import App from './App'
import { ErrorBoundary } from './components/ErrorBoundary'
import './styles/index.css'


// A release can replace lazy chunks while an older tab is open.
window.addEventListener('vite:preloadError', event => {
  if (!navigator.onLine) return
  try {
    const key = 'marketatlas:last-chunk-reload'
    if (Date.now() - Number(sessionStorage.getItem(key)) < 60000) return
    sessionStorage.setItem(key, String(Date.now()))
    event.preventDefault()
    window.location.reload()
  } catch { /* Let the error boundary handle unavailable session storage. */ }
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <ErrorBoundary>
        <ThemeProvider>
          <AuthProvider>
            <App />
          </AuthProvider>
        </ThemeProvider>
      </ErrorBoundary>
    </BrowserRouter>
  </StrictMode>,
)
