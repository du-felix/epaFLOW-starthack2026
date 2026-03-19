import { useState, useEffect } from 'react'
import { healthCheck, getLlmStatus, listApiKeys, generateApiKey } from '../api'

export const NAV_ITEMS = [
  { id: 'import',     label: 'Import Pipeline',   group: 'Workflow',  required: true,  desc: 'File upload, normalization, mapping and export wizard' },
  { id: 'normalize',  label: 'Normalize & Flag',  group: 'Workflow',  required: false, desc: 'Standalone normalization and row flagging view' },
  { id: 'mapping',    label: 'Column Mapping',    group: 'Workflow',  required: false, desc: 'Review and adjust auto-detected column mappings' },
  { id: 'db',         label: 'Database',          group: 'Workflow',  required: false, desc: 'Browse and edit records saved in the local SQLite database' },
  { id: 'validation', label: 'Validation',        group: 'Testing',   required: false, desc: 'Run cross-validation tests against ground truth data' },
  { id: 'pipeline',   label: 'Pipeline & Tests',  group: 'Testing',   required: false, desc: 'Automated pipeline runs, accuracy tests, round-trip checks' },
  { id: 'analytics',  label: 'Analytics',         group: 'Insights',  required: false, desc: 'Data quality dashboard, import history, clinic breakdown' },
  { id: 'ai',         label: 'AI Integration',    group: 'Insights',  required: false, desc: 'Local Ollama model selector and AI assistant chat' },
  { id: 'api',        label: 'API Access',        group: 'System',    required: false, desc: 'REST API docs and key management' },
  { id: 'errors',     label: 'Error Log',         group: 'System',    required: false, desc: 'All normalization and import errors in one place' },
  { id: 'chatbot',    label: 'AI Chat Widget',    group: 'System',    required: false, desc: 'Floating chat bubble powered by your local AI model' },
]

export const DEFAULT_NAV_CONFIG = Object.fromEntries(NAV_ITEMS.map(i => [i.id, true]))

export function loadNavConfig() {
  try {
    const stored = localStorage.getItem('epaccNavConfig')
    if (stored) return { ...DEFAULT_NAV_CONFIG, ...JSON.parse(stored) }
  } catch {}
  return { ...DEFAULT_NAV_CONFIG }
}

function saveNavConfig(cfg) {
  localStorage.setItem('epaccNavConfig', JSON.stringify(cfg))
}

const API_BASE = 'http://localhost:8000/api'

function CopyBtn({ text, label }) {
  const [copied, setCopied] = useState(false)
  return (
    <button
      className="st-copy-btn"
      onClick={() => { navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1500) }}
    >
      {copied ? '✓ Copied' : (label || 'Copy')}
    </button>
  )
}

export default function Settings({ aiEnabled, onToggleAi, onClose, navConfig, onNavConfigChange }) {
  const [tab, setTab] = useState('system')
  const [backendUp, setBackendUp] = useState(null)
  const [llmStatus, setLlmStatus] = useState(null)
  const [keys, setKeys] = useState([])
  const [generating, setGenerating] = useState(false)
  const [newKey, setNewKey] = useState(null)
  const [keyLabel, setKeyLabel] = useState('')

  useEffect(() => {
    healthCheck().then(() => setBackendUp(true)).catch(() => setBackendUp(false))
    getLlmStatus().then(r => setLlmStatus(r)).catch(() => setLlmStatus({ available: false }))
    listApiKeys().then(r => setKeys(r.keys)).catch(() => {})
  }, [])

  const handleGenerate = async () => {
    setGenerating(true)
    setNewKey(null)
    try {
      const res = await generateApiKey(keyLabel)
      setNewKey(res)
      setKeys(prev => [{ id: res.id, label: res.label, key_preview: `...${res.key.slice(-8)}`, created_at: res.created_at }, ...prev])
      setKeyLabel('')
    } catch {}
    setGenerating(false)
  }

  return (
    <div className="st-overlay" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="st-modal">
        <div className="st-header">
          <h2 className="st-title">Settings</h2>
          <button className="st-close" onClick={onClose} aria-label="Close">
            <svg viewBox="0 0 20 20" fill="currentColor" width="18" height="18">
              <path d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z" />
            </svg>
          </button>
        </div>

        <div className="st-tabs">
          {[['system', 'System'], ['admin', 'Admin'], ['api', 'API Access'], ['help', 'Help & Guide']].map(([id, label]) => (
            <button key={id} className={`st-tab ${tab === id ? 'active' : ''}`} onClick={() => setTab(id)}>
              {label}
            </button>
          ))}
        </div>

        <div className="st-body">
          {/* ── System tab ── */}
          {tab === 'system' && (
            <>
              {/* Connections */}
              <div className="st-section">
                <div className="st-section-title">Connections</div>
                <div className="st-status-row">
                  <span className={`status-dot ${backendUp === true ? 'green' : backendUp === false ? 'red' : 'gray'}`} />
                  <span className="st-status-name">Backend API</span>
                  <span className={`st-status-label ${backendUp === true ? 'green' : backendUp === false ? 'red' : ''}`}>
                    {backendUp === true ? 'Connected' : backendUp === false ? 'Offline' : 'Checking…'}
                  </span>
                  {backendUp === true && <span className="st-status-url">{API_BASE}</span>}
                </div>
                <div className="st-status-row">
                  <span className={`status-dot ${llmStatus?.available ? 'green' : llmStatus === null ? 'gray' : 'red'}`} />
                  <span className="st-status-name">LLM Service</span>
                  <span className={`st-status-label ${llmStatus?.available ? 'green' : llmStatus === null ? '' : 'red'}`}>
                    {llmStatus === null ? 'Checking…' : llmStatus.available ? `Connected` : 'Not configured'}
                  </span>
                  {llmStatus?.model && <span className="st-status-url">{llmStatus.model}</span>}
                </div>
              </div>

              {/* Mode toggle */}
              <div className="st-section">
                <div className="st-section-title">Processing Mode</div>
                <div className="st-mode-row">
                  <button
                    className={`st-mode-btn ${!aiEnabled ? 'active' : ''}`}
                    onClick={() => onToggleAi(false)}
                  >
                    <span className="st-mode-icon">⚡</span>
                    <div>
                      <div className="st-mode-name">Blazing</div>
                      <div className="st-mode-desc">Fast pipeline, no AI calls</div>
                    </div>
                  </button>
                  <button
                    className={`st-mode-btn ${aiEnabled ? 'active' : ''}`}
                    onClick={() => onToggleAi(true)}
                  >
                    <span className="st-mode-icon">🧠</span>
                    <div>
                      <div className="st-mode-name">Deep</div>
                      <div className="st-mode-desc">AI-powered insights &amp; analysis</div>
                    </div>
                  </button>
                </div>
                {!aiEnabled && (
                  <p className="st-mode-note">LLM Insights and anomaly detection are disabled in Blazing mode.</p>
                )}
              </div>
            </>
          )}

          {/* ── Admin tab ── */}
          {tab === 'admin' && (
            <div className="st-admin">
              <p className="st-admin-intro">
                Toggle which pages are visible in the sidebar. Hidden pages are completely removed from the UI.
                <strong> Import Pipeline is always required</strong> and cannot be hidden.
              </p>
              {['Workflow', 'Testing', 'Insights', 'System'].map(group => (
                <div key={group} className="st-section">
                  <div className="st-section-title">{group}</div>
                  {NAV_ITEMS.filter(i => i.group === group).map(item => {
                    const enabled = navConfig[item.id] !== false
                    return (
                      <div key={item.id} className={`st-admin-row ${item.required ? 'required' : ''}`}>
                        <div className="st-admin-info">
                          <span className="st-admin-label">{item.label}</span>
                          <span className="st-admin-desc">{item.desc}</span>
                        </div>
                        <button
                          className={`st-toggle ${enabled ? 'on' : 'off'}`}
                          onClick={() => {
                            if (item.required) return
                            const next = { ...navConfig, [item.id]: !enabled }
                            saveNavConfig(next)
                            onNavConfigChange(next)
                          }}
                          disabled={item.required}
                          title={item.required ? 'Required — cannot be hidden' : (enabled ? 'Click to hide' : 'Click to show')}
                        >
                          <span className="st-toggle-knob" />
                        </button>
                      </div>
                    )
                  })}
                </div>
              ))}
              <button
                className="btn outline small"
                style={{ marginTop: 8 }}
                onClick={() => {
                  const reset = { ...DEFAULT_NAV_CONFIG }
                  saveNavConfig(reset)
                  onNavConfigChange(reset)
                }}
              >
                Reset to defaults
              </button>
            </div>
          )}

          {/* ── API Access tab ── */}
          {tab === 'api' && (
            <>
              <div className="st-section">
                <div className="st-section-title">Data Catalog</div>
                <p className="st-desc">
                  Base endpoint: <code>{API_BASE}/data/</code>
                  <CopyBtn text={`${API_BASE}/data/`} />
                </p>
                <p className="st-desc">Returns all available tables with row counts. No auth required.</p>
              </div>

              <div className="st-section">
                <div className="st-section-title">Query a Table</div>
                <div className="st-code-block">
                  <code>GET {API_BASE}/data/&#123;table&#125;/?api_key=KEY</code>
                </div>
                <div className="st-code-block" style={{ marginTop: 6 }}>
                  <code>GET {API_BASE}/data/&#123;table&#125;/?api_key=KEY&amp;format=csv</code>
                </div>
                <div className="st-code-block" style={{ marginTop: 6 }}>
                  <code>?limit=1000&amp;offset=0 &nbsp;— max 10 000 rows per request</code>
                </div>
                <p className="st-desc" style={{ marginTop: 8 }}>
                  Or use header: <code>Authorization: Bearer KEY</code>
                </p>
              </div>

              <div className="st-section">
                <div className="st-section-title">API Keys</div>

                {newKey && (
                  <div className="st-new-key">
                    <span>Copy now — won't be shown again:</span>
                    <code className="st-key-full">{newKey.key}</code>
                    <CopyBtn text={newKey.key} label="Copy Key" />
                  </div>
                )}

                <div className="st-generate-row">
                  <input
                    className="nf-input"
                    placeholder="Label (optional)"
                    value={keyLabel}
                    onChange={e => setKeyLabel(e.target.value)}
                    onKeyDown={e => e.key === 'Enter' && handleGenerate()}
                    style={{ flex: 1 }}
                  />
                  <button className="btn primary small" onClick={handleGenerate} disabled={generating}>
                    {generating ? 'Generating…' : '+ New Key'}
                  </button>
                </div>

                <div className="st-key-list">
                  {keys.length === 0 && <p className="st-empty">No keys yet</p>}
                  {keys.map(k => (
                    <div key={k.id} className="st-key-row">
                      <span className="st-key-label">{k.label || <em>unlabelled</em>}</span>
                      <code className="st-key-preview">{k.key_preview}</code>
                      <span className="st-key-date">{new Date(k.created_at).toLocaleDateString()}</span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}

          {/* ── Help tab ── */}
          {tab === 'help' && (
            <div className="st-help">
              <h3>How to use epaFLOW Smart Data Mapping</h3>

              <div className="st-help-section">
                <h4>🚀 Quick Start</h4>
                <p>The fastest way to get data into epaFLOW is the <strong>Import Pipeline</strong> — a 4-step wizard that handles everything in one flow.</p>
                <ol>
                  <li>Go to <strong>Import Pipeline</strong> in the sidebar</li>
                  <li>Drop your CSV, XLSX, or PDF files onto the upload zone</li>
                  <li>Review flagged rows and fix any errors inline (double-click a cell to edit)</li>
                  <li>Confirm or adjust the auto-detected column mappings</li>
                  <li>Save to the database or download as SQLite / CSV</li>
                </ol>
              </div>

              <div className="st-help-section">
                <h4>📁 Supported Formats</h4>
                <ul>
                  <li><strong>CSV / XLSX / XLS</strong> — tabular data, auto-detected table type</li>
                  <li><strong>PDF</strong> — nursing reports and structured documents</li>
                  <li>Multiple files can be uploaded at once (multi-clinic mode)</li>
                </ul>
              </div>

              <div className="st-help-section">
                <h4>🏥 Target Tables</h4>
                <ul>
                  <li><strong>Case Data</strong> — patient demographics, ICD, DRG</li>
                  <li><strong>Lab Results</strong> — 15 lab parameters with flags &amp; reference ranges</li>
                  <li><strong>ICD-10 / OPS</strong> — diagnosis and procedure codes</li>
                  <li><strong>epaAC Assessments</strong> — E0I/E2I item codes (~235 columns)</li>
                  <li><strong>Device Motion</strong> — hourly aggregated sensor data</li>
                  <li><strong>Device Motion 1Hz</strong> — raw accelerometer + pressure mat</li>
                  <li><strong>Medications</strong> — orders, changes, administrations</li>
                  <li><strong>Nursing Reports</strong> — free-text shift notes</li>
                </ul>
              </div>

              <div className="st-help-section">
                <h4>✏️ Editing Data</h4>
                <ul>
                  <li><strong>Double-click</strong> any cell to edit it inline</li>
                  <li>Press <kbd>Enter</kbd> to confirm, <kbd>Escape</kbd> to cancel</li>
                  <li>Edits are staged (shown in yellow) until you click <strong>Apply edits</strong></li>
                  <li>After applying, rows are automatically re-flagged</li>
                </ul>
              </div>

              <div className="st-help-section">
                <h4>🗺️ Column Mapping</h4>
                <ul>
                  <li>Column names are automatically matched to epaFLOW target fields</li>
                  <li>Use the <strong>Column Mapping</strong> tab to review and adjust mappings</li>
                  <li>Unmapped columns are highlighted in orange</li>
                  <li>Click <strong>Apply changes</strong> to save your mapping edits</li>
                </ul>
              </div>

              <div className="st-help-section">
                <h4>📊 Analytics</h4>
                <p>The <strong>Analytics</strong> page shows data quality metrics across all imports: clean vs corrupted row counts, per-table breakdowns, and a run history log.</p>
              </div>

              <div className="st-help-section">
                <h4>🔌 API Access</h4>
                <p>Generate an API key in the <em>API Access</em> tab above and query the database directly:</p>
                <div className="st-code-block">
                  <code>GET /api/data/import_labs_data/?api_key=YOUR_KEY</code>
                </div>
                <p style={{ marginTop: 6 }}>Add <code>&amp;format=csv</code> to download as CSV, or <code>&amp;limit=N&amp;offset=M</code> to paginate.</p>
              </div>

              <div className="st-help-section">
                <h4>⚡ Blazing vs 🧠 Deep Mode</h4>
                <p><strong>Blazing mode</strong> runs the full normalization and mapping pipeline without any AI calls — fastest option for large datasets.</p>
                <p><strong>Deep mode</strong> enables the LLM Insights page for AI-powered nursing note analysis and anomaly detection.</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
