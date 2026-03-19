import { useState, useEffect } from 'react'
import './App.css'
import Pipeline from './components/Pipeline'
import Analytics from './components/Analytics'
import LlmInsights from './components/LlmInsights'
import NormalizeFlag from './components/NormalizeFlag'
import MappingView from './components/MappingView'
import Validation from './components/Validation'
import ImportPipeline from './components/ImportPipeline'
import ApiAccess from './components/ApiAccess'
import Settings from './components/Settings'
import DbViewer from './components/DbViewer'
import ErrorLogViewer from './components/ErrorLogViewer'
import { healthCheck } from './api'

function App() {
  const [backendUp, setBackendUp] = useState(null)
  const [activeTab, setActiveTab] = useState('import')
  const [showSettings, setShowSettings] = useState(false)
  const [aiEnabled, setAiEnabled] = useState(() => localStorage.getItem('epaccMode') !== 'blazing')
  const [errorCount, setErrorCount] = useState(0)

  const toggleAi = (val) => {
    setAiEnabled(val)
    localStorage.setItem('epaccMode', val ? 'deep' : 'blazing')
  }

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

          <button
            className={`nav-btn ${activeTab === 'db' ? 'active' : ''}`}
            onClick={() => setActiveTab('db')}
          >
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M20.25 6.375c0 2.278-3.694 4.125-8.25 4.125S3.75 8.653 3.75 6.375m16.5 0c0-2.278-3.694-4.125-8.25-4.125S3.75 4.097 3.75 6.375m16.5 0v11.25c0 2.278-3.694 4.125-8.25 4.125s-8.25-1.847-8.25-4.125V6.375m16.5 5.625c0 2.278-3.694 4.125-8.25 4.125s-8.25-1.847-8.25-4.125" />
              </svg>
            </span>
            <span className="nav-label">Database</span>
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
          <button
            className={`nav-btn ${activeTab === 'api' ? 'active' : ''}`}
            onClick={() => setActiveTab('api')}
          >
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M7 16l-4-4 4-4m10 8l4-4-4-4M14 4l-4 16" />
              </svg>
            </span>
            <span className="nav-label">API Access</span>
          </button>
          <button
            className={`nav-btn ${activeTab === 'errors' ? 'active' : ''}`}
            onClick={() => setActiveTab('errors')}
          >
            <span className="nav-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z" />
              </svg>
            </span>
            <span className="nav-label">
              Error Log
              {errorCount > 0 && <span className="nav-error-badge">{errorCount > 99 ? '99+' : errorCount}</span>}
            </span>
          </button>
        </nav>
        <div className="sidebar-bottom">
          <div className="backend-status">
            <span className={`status-dot ${backendUp === true ? 'green' : backendUp === false ? 'red' : 'gray'}`} />
            <span className="status-text">
              {backendUp === true ? 'Connected' : backendUp === false ? 'Offline' : 'Connecting...'}
            </span>
            <span className={`st-mode-badge ${aiEnabled ? 'deep' : 'blazing'}`}>
              {aiEnabled ? '🧠' : '⚡'}
            </span>
          </div>
          <button className="st-gear-btn" onClick={() => setShowSettings(true)} title="Settings">
            <svg viewBox="0 0 20 20" fill="currentColor" width="16" height="16">
              <path fillRule="evenodd" d="M7.84 1.804A1 1 0 018.82 1h2.36a1 1 0 01.98.804l.331 1.652a6.993 6.993 0 011.929 1.115l1.598-.54a1 1 0 011.186.447l1.18 2.044a1 1 0 01-.205 1.251l-1.267 1.113a7.047 7.047 0 010 2.228l1.267 1.113a1 1 0 01.206 1.25l-1.18 2.045a1 1 0 01-1.187.447l-1.598-.54a6.993 6.993 0 01-1.929 1.115l-.33 1.652a1 1 0 01-.98.804H8.82a1 1 0 01-.98-.804l-.331-1.652a6.993 6.993 0 01-1.929-1.115l-1.598.54a1 1 0 01-1.186-.447l-1.18-2.044a1 1 0 01.205-1.251l1.267-1.114a7.05 7.05 0 010-2.227L1.821 7.773a1 1 0 01-.206-1.25l1.18-2.045a1 1 0 011.187-.447l1.598.54A6.993 6.993 0 017.51 3.456l.33-1.652zM10 13a3 3 0 100-6 3 3 0 000 6z" clipRule="evenodd" />
            </svg>
            Settings
          </button>
        </div>
      </aside>
      <main className="content">
        {activeTab === 'import' && <ImportPipeline />}
        {activeTab === 'normalize' && <NormalizeFlag />}
        {activeTab === 'mapping' && <MappingView />}
        {activeTab === 'validation' && <Validation />}
        {activeTab === 'pipeline' && <Pipeline />}
        {activeTab === 'llm' && aiEnabled && <LlmInsights />}
        {activeTab === 'analytics' && <Analytics />}
        {activeTab === 'api' && <ApiAccess />}
        {activeTab === 'db' && <DbViewer />}
        {activeTab === 'errors' && <ErrorLogViewer onCountChange={setErrorCount} />}
        {activeTab === 'llm' && !aiEnabled && (
          <div className="page">
            <div className="page-top">
              <h1 className="page-title">LLM Insights</h1>
            </div>
            <div className="st-blazing-notice">
              <span className="st-blazing-icon">⚡</span>
              <div>
                <strong>Blazing mode is active</strong>
                <p>AI features are disabled. Switch to <strong>Deep</strong> mode in Settings to enable LLM insights.</p>
              </div>
              <button className="btn primary small" onClick={() => setShowSettings(true)}>Open Settings</button>
            </div>
          </div>
        )}
      </main>
      {showSettings && (
        <Settings aiEnabled={aiEnabled} onToggleAi={toggleAi} onClose={() => setShowSettings(false)} />
      )}
    </div>
  )
}

export default App
