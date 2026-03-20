import { useState, useEffect } from 'react'
import './App.css'
import Pipeline from './components/Pipeline'
import Analytics from './components/Analytics'
import NormalizeFlag from './components/NormalizeFlag'
import MappingView from './components/MappingView'
import Validation from './components/Validation'
import ImportPipeline from './components/ImportPipeline'
import ApiAccess from './components/ApiAccess'
import AiIntegration from './components/AiIntegration'
import Settings, { loadNavConfig } from './components/Settings'
import DbViewer from './components/DbViewer'
import ErrorLogViewer from './components/ErrorLogViewer'
import ChatWidget from './components/ChatWidget'
import { healthCheck } from './api'

function App() {
  const [backendUp, setBackendUp] = useState(null)
  const [activeTab, setActiveTab] = useState('import')
  const [showSettings, setShowSettings] = useState(false)
  const [aiEnabled, setAiEnabled] = useState(() => localStorage.getItem('epaccMode') !== 'blazing')
  const [errorCount, setErrorCount] = useState(0)
  const [navConfig, setNavConfig] = useState(loadNavConfig)
  const [importRunning, setImportRunning] = useState(false)
  const [validationRunning, setValidationRunning] = useState(false)
  const [pipelineRunning, setPipelineRunning] = useState(false)

  const handleNavConfigChange = (cfg) => {
    setNavConfig(cfg)
    // If active tab was just hidden, redirect to import
    if (!cfg[activeTab]) setActiveTab('import')
  }

  const show = (id) => navConfig[id] !== false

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
            <span className="logo-mark">epa</span><span className="logo-accent">FLOW</span>
          </div>
          <div className="logo-sub">Smart Health Data Mapping</div>
          <div className="logo-team">by team unicorn</div>
        </div>
        <nav className="nav">
          {/* Ingest */}
          <div className="nav-section-label">Ingest</div>
          <button className={`nav-btn ${activeTab === 'import' ? 'active' : ''}`} onClick={() => setActiveTab('import')}>
            <span className="nav-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5M16.5 12L12 16.5m0 0L7.5 12m4.5 4.5V3" /></svg></span>
            <span className="nav-label">Import & Map</span>
            {importRunning && activeTab !== 'import' && <span className="nav-running-dot" title="Processing in background…" />}
          </button>

          {/* Review */}
          {(show('normalize') || show('mapping') || show('db')) && <div className="nav-section-label">Review</div>}
          {show('normalize') && <button className={`nav-btn ${activeTab === 'normalize' ? 'active' : ''}`} onClick={() => setActiveTab('normalize')}>
            <span className="nav-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg></span>
            <span className="nav-label">Data Quality</span>
          </button>}
          {show('mapping') && <button className={`nav-btn ${activeTab === 'mapping' ? 'active' : ''}`} onClick={() => setActiveTab('mapping')}>
            <span className="nav-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M7.5 21L3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5" /></svg></span>
            <span className="nav-label">Field Mapping</span>
          </button>}
          {show('db') && <button className={`nav-btn ${activeTab === 'db' ? 'active' : ''}`} onClick={() => setActiveTab('db')}>
            <span className="nav-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M20.25 6.375c0 2.278-3.694 4.125-8.25 4.125S3.75 8.653 3.75 6.375m16.5 0c0-2.278-3.694-4.125-8.25-4.125S3.75 4.097 3.75 6.375m16.5 0v11.25c0 2.278-3.694 4.125-8.25 4.125s-8.25-1.847-8.25-4.125V6.375m16.5 5.625c0 2.278-3.694 4.125-8.25 4.125s-8.25-1.847-8.25-4.125" /></svg></span>
            <span className="nav-label">Database</span>
          </button>}

          {/* Analyse */}
          {(show('analytics') || show('validation') || show('pipeline')) && <div className="nav-section-label">Analyse</div>}
          {show('analytics') && <button className={`nav-btn ${activeTab === 'analytics' ? 'active' : ''}`} onClick={() => setActiveTab('analytics')}>
            <span className="nav-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M3 3v18h18" /><path d="M7 16l4-8 4 4 4-6" /></svg></span>
            <span className="nav-label">Analytics</span>
          </button>}
          {show('validation') && <button className={`nav-btn ${activeTab === 'validation' ? 'active' : ''}`} onClick={() => setActiveTab('validation')}>
            <span className="nav-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M10.5 6a7.5 7.5 0 107.5 7.5h-7.5V6z" /><path d="M13.5 10.5H21A7.5 7.5 0 0013.5 3v7.5z" /></svg></span>
            <span className="nav-label">Validation</span>
            {validationRunning && activeTab !== 'validation' && <span className="nav-running-dot" title="Validation running…" />}
          </button>}
          {show('pipeline') && <button className={`nav-btn ${activeTab === 'pipeline' ? 'active' : ''}`} onClick={() => setActiveTab('pipeline')}>
            <span className="nav-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M3.75 6A2.25 2.25 0 016 3.75h2.25A2.25 2.25 0 0110.5 6v2.25a2.25 2.25 0 01-2.25 2.25H6a2.25 2.25 0 01-2.25-2.25V6zM3.75 15.75A2.25 2.25 0 016 13.5h2.25a2.25 2.25 0 012.25 2.25V18a2.25 2.25 0 01-2.25 2.25H6A2.25 2.25 0 013.75 18v-2.25zM13.5 6a2.25 2.25 0 012.25-2.25H18A2.25 2.25 0 0120.25 6v2.25A2.25 2.25 0 0118 10.5h-2.25a2.25 2.25 0 01-2.25-2.25V6zM13.5 15.75a2.25 2.25 0 012.25-2.25H18a2.25 2.25 0 012.25 2.25V18A2.25 2.25 0 0118 20.25h-2.25A2.25 2.25 0 0113.5 18v-2.25z" /></svg></span>
            <span className="nav-label">Test Suite</span>
            {pipelineRunning && activeTab !== 'pipeline' && <span className="nav-running-dot" title="Test running…" />}
          </button>}

          {/* System */}
          {(show('ai') || show('api') || show('errors')) && <div className="nav-section-label">System</div>}
          {show('ai') && <button className={`nav-btn ${activeTab === 'ai' ? 'active' : ''}`} onClick={() => setActiveTab('ai')}>
            <span className="nav-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M8.25 3v1.5M4.5 8.25H3m18 0h-1.5M4.5 12H3m18 0h-1.5m-15 3.75H3m18 0h-1.5M8.25 19.5V21M12 3v1.5m0 15V21m3.75-18v1.5m0 15V21m-9-1.5h10.5a2.25 2.25 0 002.25-2.25V6.75a2.25 2.25 0 00-2.25-2.25H6.75A2.25 2.25 0 004.5 6.75v10.5a2.25 2.25 0 002.25 2.25zm.75-12h9v9h-9v-9z" /></svg></span>
            <span className="nav-label">AI Models</span>
          </button>}
          {show('api') && <button className={`nav-btn ${activeTab === 'api' ? 'active' : ''}`} onClick={() => setActiveTab('api')}>
            <span className="nav-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M7 16l-4-4 4-4m10 8l4-4-4-4M14 4l-4 16" /></svg></span>
            <span className="nav-label">API Access</span>
          </button>}
          {show('errors') && <button className={`nav-btn ${activeTab === 'errors' ? 'active' : ''}`} onClick={() => setActiveTab('errors')}>
            <span className="nav-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z" /></svg></span>
            <span className="nav-label">
              Error Log
              {errorCount > 0 && <span className="nav-error-badge">{errorCount > 99 ? '99+' : errorCount}</span>}
            </span>
          </button>}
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
        <div style={activeTab !== 'import' ? { display: 'none' } : undefined}>
          <ImportPipeline onRunningChange={setImportRunning} />
        </div>
        {show('normalize') && (
          <div style={activeTab !== 'normalize' ? { display: 'none' } : undefined}>
            <NormalizeFlag />
          </div>
        )}
        {show('mapping') && (
          <div style={activeTab !== 'mapping' ? { display: 'none' } : undefined}>
            <MappingView />
          </div>
        )}
        {show('db') && (
          <div style={activeTab !== 'db' ? { display: 'none' } : undefined}>
            <DbViewer />
          </div>
        )}
        {show('analytics') && (
          <div style={activeTab !== 'analytics' ? { display: 'none' } : undefined}>
            <Analytics />
          </div>
        )}
        {show('validation') && (
          <div style={activeTab !== 'validation' ? { display: 'none' } : undefined}>
            <Validation onRunningChange={setValidationRunning} />
          </div>
        )}
        {show('pipeline') && (
          <div style={activeTab !== 'pipeline' ? { display: 'none' } : undefined}>
            <Pipeline onRunningChange={setPipelineRunning} />
          </div>
        )}
        {show('ai') && (
          <div style={activeTab !== 'ai' ? { display: 'none' } : undefined}>
            <AiIntegration />
          </div>
        )}
        {show('api') && (
          <div style={activeTab !== 'api' ? { display: 'none' } : undefined}>
            <ApiAccess />
          </div>
        )}
        {show('errors') && (
          <div style={activeTab !== 'errors' ? { display: 'none' } : undefined}>
            <ErrorLogViewer onCountChange={setErrorCount} />
          </div>
        )}
      </main>
      {show('chatbot') && <ChatWidget />}
      {showSettings && (
        <Settings
          aiEnabled={aiEnabled}
          onToggleAi={toggleAi}
          onClose={() => setShowSettings(false)}
          navConfig={navConfig}
          onNavConfigChange={handleNavConfigChange}
        />
      )}
    </div>
  )
}

export default App
