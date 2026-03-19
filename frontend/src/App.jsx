import { useState, useEffect } from 'react'
import './App.css'
import Pipeline from './components/Pipeline'
import Analytics from './components/Analytics'
import { healthCheck } from './api'

function App() {
  const [page, setPage] = useState('pipeline')
  const [backendUp, setBackendUp] = useState(null)

  useEffect(() => {
    healthCheck().then(() => setBackendUp(true)).catch(() => setBackendUp(false))
  }, [])

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="sidebar-header">
          <div className="logo">epaCC</div>
          <div className="logo-sub">Smart Health Data Mapping</div>
        </div>
        <nav className="nav">
          <button className={`nav-btn ${page === 'pipeline' ? 'active' : ''}`} onClick={() => setPage('pipeline')}>
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M9 11l3 3L22 4"/>
                <path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/>
              </svg>
            </span>
            <span className="nav-label">Pipeline</span>
          </button>
          <button className={`nav-btn ${page === 'analytics' ? 'active' : ''}`} onClick={() => setPage('analytics')}>
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M3 3v18h18" />
                <path d="M7 16l4-8 4 4 4-6" />
              </svg>
            </span>
            <span className="nav-label">Analytics</span>
          </button>
        </nav>
        <div className="sidebar-bottom">
          <div className="backend-status">
            <span className={`dot ${backendUp === true ? 'green' : backendUp === false ? 'red' : 'gray'}`} />
            {backendUp === true ? 'Backend connected' : backendUp === false ? 'Backend offline' : 'Connecting...'}
          </div>
        </div>
      </aside>
      <main className="content">
        {page === 'pipeline' && <Pipeline />}
        {page === 'analytics' && <Analytics />}
      </main>
    </div>
  )
}

export default App
