import { useState, useEffect } from 'react'
import { getLlmStatus } from '../api'

const RECOMMENDED = [
  { id: 'phi4-mini', label: 'Phi 4 Mini', size: '2.5B', desc: 'Best balance of speed and quality for schema mapping tasks.', tag: 'Recommended', tagColor: 'green' },
  { id: 'qwen2.5:1.5b', label: 'Qwen 2.5', size: '1.5B', desc: 'Smallest model available — near-instant responses.', tag: 'Fastest', tagColor: 'blue' },
  { id: 'llama3.2:1b', label: 'Llama 3.2', size: '1B', desc: "Meta's compact model, versatile general-purpose tasks.", tag: '', tagColor: '' },
  { id: 'mistral', label: 'Mistral', size: '7B', desc: 'Balanced quality and reasoning, good for complex mappings.', tag: 'Balanced', tagColor: 'yellow' },
  { id: 'phi3.5', label: 'Phi 3.5 Mini', size: '3.8B', desc: 'Strong structured output, predecessor to Phi 4.', tag: '', tagColor: '' },
  { id: 'gemma3:1b', label: 'Gemma 3', size: '1B', desc: "Google's tiny model — ultra-light footprint.", tag: '', tagColor: '' },
]

function CopyBtn({ text }) {
  const [copied, setCopied] = useState(false)
  const click = () => { navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1500) }
  return <button className="ai-copy-btn" onClick={click}>{copied ? '✓ Copied' : 'Copy'}</button>
}

function CodeBlock({ children }) {
  return (
    <div className="ai-code-block">
      <code>{children}</code>
      <CopyBtn text={children} />
    </div>
  )
}

function HelpPanel() {
  return (
    <div className="ai-help-panel">
      <h3 className="ai-help-title">Setting up Ollama</h3>
      <p className="ai-help-intro">
        This app uses <strong>Ollama</strong> to run AI models locally — no internet required, fully on-premises.
      </p>
      <div className="ai-help-steps">
        <div className="ai-help-step">
          <div className="ai-step-num">1</div>
          <div className="ai-step-body">
            <strong>Install Ollama</strong>
            <p>Download and install from <span className="ai-mono">ollama.com</span></p>
            <div className="ai-step-chips">
              <span className="ai-chip">Windows</span>
              <span className="ai-chip">macOS</span>
              <span className="ai-chip">Linux</span>
            </div>
          </div>
        </div>
        <div className="ai-help-step">
          <div className="ai-step-num">2</div>
          <div className="ai-step-body">
            <strong>Start the server</strong>
            <p>Run this in your terminal once — it keeps running in the background on port 11434.</p>
            <CodeBlock>ollama serve</CodeBlock>
            <div className="ai-help-note warn" style={{ marginTop: 8 }}>
              <strong>Getting "error: bind: address already in use"?</strong> Ollama is already running — close the terminal and click Refresh above.
            </div>
          </div>
        </div>
        <div className="ai-help-step">
          <div className="ai-step-num">3</div>
          <div className="ai-step-body">
            <strong>Pull a model</strong>
            <p>We recommend <strong>phi4-mini</strong> — fast and accurate for schema alignment.</p>
            <CodeBlock>ollama pull phi4-mini</CodeBlock>
            <p className="ai-help-alt">Or for the fastest option:</p>
            <CodeBlock>ollama pull qwen2.5:1.5b</CodeBlock>
          </div>
        </div>
        <div className="ai-help-step">
          <div className="ai-step-num">4</div>
          <div className="ai-step-body">
            <strong>Select your model below</strong>
            <p>Click <strong>Refresh</strong> to detect installed models, then click one to select it. Your choice is saved automatically.</p>
          </div>
        </div>
      </div>
      <div className="ai-help-note" style={{ marginTop: 16 }}>
        <strong>Tip:</strong> Check installed models anytime with <span className="ai-mono">ollama list</span>
      </div>
    </div>
  )
}

export default function AiIntegration() {
  const [showHelp, setShowHelp] = useState(false)
  const [ollamaStatus, setOllamaStatus] = useState('checking')
  const [availableModels, setAvailableModels] = useState([])
  const [activeModel, setActiveModel] = useState(null) // actually running model (from backend)
  const [selectedModel, setSelectedModel] = useState(() => localStorage.getItem('ollamaModel') || 'phi4-mini')
  const [checking, setChecking] = useState(false)

  const checkOllama = async () => {
    setChecking(true)
    setOllamaStatus('checking')
    try {
      const data = await getLlmStatus()
      setAvailableModels(data.models || [])
      setActiveModel(data.model || null)
      setOllamaStatus(data.available ? 'connected' : 'offline')
    } catch {
      setAvailableModels([])
      setActiveModel(null)
      setOllamaStatus('offline')
    }
    setChecking(false)
  }

  useEffect(() => { checkOllama() }, [])

  const selectModel = (id) => {
    setSelectedModel(id)
    localStorage.setItem('ollamaModel', id)
  }

  const recommendedIds = new Set(RECOMMENDED.map((r) => r.id))
  const extraInstalled = availableModels.filter((m) => !recommendedIds.has(m))

  const statusDot = ollamaStatus === 'connected' ? 'green' : ollamaStatus === 'offline' ? 'red' : 'gray'

  // The model that will actually be used (selected if installed, else first installed)
  const effectiveModel = availableModels.includes(selectedModel)
    ? selectedModel
    : availableModels[0] || null

  return (
    <div className="page">
      <div className="page-top">
        <div>
          <h1 className="page-title">AI Integration</h1>
          <p className="page-sub">Local on-premises AI — no internet required</p>
        </div>
        <button className="ai-help-btn" onClick={() => setShowHelp((h) => !h)}>
          {showHelp ? '✕ Close' : 'Help'}
        </button>
      </div>

      {showHelp && <HelpPanel />}

      {/* Status + active model bar */}
      <div className="ai-status-bar">
        <div className="ai-status-left">
          <span className={`status-dot ${statusDot}`} />
          <span className="ai-status-label">
            {ollamaStatus === 'connected' ? 'Ollama connected' : ollamaStatus === 'offline' ? 'Ollama not running' : 'Checking…'}
          </span>
          {ollamaStatus === 'connected' && availableModels.length > 0 && (
            <span className="ai-status-count">{availableModels.length} model{availableModels.length !== 1 ? 's' : ''} installed</span>
          )}
        </div>
        <button className="btn outline small" onClick={checkOllama} disabled={checking}>
          {checking ? 'Checking…' : '↻ Refresh'}
        </button>
      </div>

      {/* Running model banner */}
      {effectiveModel && (
        <div className="ai-running-banner">
          <div className="ai-running-left">
            <div className="ai-running-dot" />
            <div>
              <div className="ai-running-label">Currently running</div>
              <div className="ai-running-model">{effectiveModel}</div>
            </div>
          </div>
          {effectiveModel !== selectedModel && (
            <span className="ai-running-note">
              <em>{selectedModel}</em> not installed — using fallback
            </span>
          )}
        </div>
      )}

      {/* Recommended grid */}
      <div className="ai-section">
        <div className="ai-section-header">
          <h2 className="ai-section-title">Select Model</h2>
          <span className="ai-section-sub">Click a model to set it as active for the AI assistant and schema mapping</span>
        </div>
        <div className="ai-model-grid">
          {RECOMMENDED.map((m) => {
            const installed = availableModels.includes(m.id)
            const active = selectedModel === m.id
            return (
              <button key={m.id} className={`ai-model-card ${active ? 'active' : ''}`} onClick={() => selectModel(m.id)}>
                <div className="ai-model-top">
                  <div className="ai-model-name">
                    {m.label}
                    <span className="ai-model-size">{m.size}</span>
                  </div>
                  <div className="ai-model-badges">
                    {m.tag && <span className={`ai-tag ${m.tagColor}`}>{m.tag}</span>}
                    {installed && <span className="ai-tag gray">Installed</span>}
                  </div>
                </div>
                <p className="ai-model-desc">{m.desc}</p>
                {!installed && <div className="ai-model-pull"><span className="ai-mono">ollama pull {m.id}</span></div>}
                {active && <div className="ai-model-active-mark">✓ Selected</div>}
              </button>
            )
          })}
        </div>
      </div>

      {extraInstalled.length > 0 && (
        <div className="ai-section">
          <div className="ai-section-header">
            <h2 className="ai-section-title">Other Installed Models</h2>
            <span className="ai-section-sub">Detected from your Ollama installation</span>
          </div>
          <div className="ai-extra-list">
            {extraInstalled.map((m) => (
              <button key={m} className={`ai-extra-item ${selectedModel === m ? 'active' : ''}`} onClick={() => selectModel(m)}>
                <span className="ai-extra-name">{m}</span>
                <span className="ai-tag gray">Installed</span>
                {selectedModel === m && <span className="ai-model-active-mark">✓ Selected</span>}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
