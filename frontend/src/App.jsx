import { useState, useEffect } from 'react'
import './App.css'
import Pipeline from './components/Pipeline'
import { healthCheck } from './api'

function App() {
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
          <button className="nav-btn active">
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M9 11l3 3L22 4"/>
                <path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/>
              </svg>
            </span>
            <span className="nav-label">Pipeline</span>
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
        <Pipeline />
      </main>
    </div>
  )
}

export default App
