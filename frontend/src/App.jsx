import { useState, useEffect } from 'react'
import './App.css'
import Pipeline from './components/Pipeline'
import Analytics from './components/Analytics'
import LlmInsights from './components/LlmInsights'
import NormalizeFlag from './components/NormalizeFlag'
import MappingView from './components/MappingView'
import Validation from './components/Validation'
import ImportPipeline from './components/ImportPipeline'
import { healthCheck } from './api'

function App() {
  const [backendUp, setBackendUp] = useState(null)
  const [activeTab, setActiveTab] = useState('import')

  useEffect(() => {
    healthCheck().then(() => setBackendUp(true)).catch(() => setBackendUp(false))
  }, [])

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="sidebar-header">
          <div className="logo">
            <span className="logo-mark">epa</span><span className="logo-accent">CC</span>
          </div>
          <div className="logo-sub">Smart Health Data Mapping</div>
        </div>
        <nav className="nav">
          <div className="nav-section-label">Workflow</div>
          <button
            className={`nav-btn ${activeTab === 'import' ? 'active' : ''}`}
            onClick={() => setActiveTab('import')}
          >
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5M16.5 12L12 16.5m0 0L7.5 12m4.5 4.5V3" />
              </svg>
            </span>
            <span className="nav-label">Import Pipeline</span>
          </button>
          <button
            className={`nav-btn ${activeTab === 'normalize' ? 'active' : ''}`}
            onClick={() => setActiveTab('normalize')}
          >
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            </span>
            <span className="nav-label">Normalize &amp; Flag</span>
          </button>
          <button
            className={`nav-btn ${activeTab === 'mapping' ? 'active' : ''}`}
            onClick={() => setActiveTab('mapping')}
          >
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M7.5 21L3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5" />
              </svg>
            </span>
            <span className="nav-label">Column Mapping</span>
          </button>

          <div className="nav-section-label" style={{ marginTop: 16 }}>Testing</div>
          <button
            className={`nav-btn ${activeTab === 'validation' ? 'active' : ''}`}
            onClick={() => setActiveTab('validation')}
          >
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M10.5 6a7.5 7.5 0 107.5 7.5h-7.5V6z" />
                <path d="M13.5 10.5H21A7.5 7.5 0 0013.5 3v7.5z" />
              </svg>
            </span>
            <span className="nav-label">Validation</span>
          </button>
          <button
            className={`nav-btn ${activeTab === 'pipeline' ? 'active' : ''}`}
            onClick={() => setActiveTab('pipeline')}
          >
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M3.75 6A2.25 2.25 0 016 3.75h2.25A2.25 2.25 0 0110.5 6v2.25a2.25 2.25 0 01-2.25 2.25H6a2.25 2.25 0 01-2.25-2.25V6zM3.75 15.75A2.25 2.25 0 016 13.5h2.25a2.25 2.25 0 012.25 2.25V18a2.25 2.25 0 01-2.25 2.25H6A2.25 2.25 0 013.75 18v-2.25zM13.5 6a2.25 2.25 0 012.25-2.25H18A2.25 2.25 0 0120.25 6v2.25A2.25 2.25 0 0118 10.5h-2.25a2.25 2.25 0 01-2.25-2.25V6zM13.5 15.75a2.25 2.25 0 012.25-2.25H18a2.25 2.25 0 012.25 2.25V18A2.25 2.25 0 0118 20.25h-2.25A2.25 2.25 0 0113.5 18v-2.25z" />
              </svg>
            </span>
            <span className="nav-label">Pipeline &amp; Tests</span>
          </button>
          <button
            className={`nav-btn ${activeTab === 'llm' ? 'active' : ''}`}
            onClick={() => setActiveTab('llm')}
          >
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09zM18.259 8.715L18 9.75l-.259-1.035a3.375 3.375 0 00-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 002.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 002.455 2.456L21.75 6l-1.036.259a3.375 3.375 0 00-2.455 2.456zM16.894 20.567L16.5 21.75l-.394-1.183a2.25 2.25 0 00-1.423-1.423L13.5 18.75l1.183-.394a2.25 2.25 0 001.423-1.423l.394-1.183.394 1.183a2.25 2.25 0 001.423 1.423l1.183.394-1.183.394a2.25 2.25 0 00-1.423 1.423z" />
              </svg>
            </span>
            <span className="nav-label">LLM Insights</span>
          </button>
          <button
            className={`nav-btn ${activeTab === 'analytics' ? 'active' : ''}`}
            onClick={() => setActiveTab('analytics')}
          >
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
            <span className={`status-dot ${backendUp === true ? 'green' : backendUp === false ? 'red' : 'gray'}`} />
            <span className="status-text">
              {backendUp === true ? 'Backend connected' : backendUp === false ? 'Backend offline' : 'Connecting...'}
            </span>
          </div>
        </div>
      </aside>
      <main className="content">
        {activeTab === 'import' && <ImportPipeline />}
        {activeTab === 'normalize' && <NormalizeFlag />}
        {activeTab === 'mapping' && <MappingView />}
        {activeTab === 'validation' && <Validation />}
        {activeTab === 'pipeline' && <Pipeline />}
        {activeTab === 'llm' && <LlmInsights />}
        {activeTab === 'analytics' && <Analytics />}
      </main>
    </div>
  )
}

export default App
