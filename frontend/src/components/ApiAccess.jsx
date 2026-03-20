import { useState, useEffect } from 'react'
import { listApiKeys, generateApiKey, deleteApiKey, dataEndpointUrl } from '../api'

const TABLES = [
  { key: 'case_data', label: 'Case Data' },
  { key: 'import_labs_data', label: 'Lab Results' },
  { key: 'import_icd10_data', label: 'ICD-10 / OPS' },
  { key: 'import_ac_data', label: 'epaAC Assessments' },
  { key: 'import_device_motion_data', label: 'Device Motion (Hourly)' },
  { key: 'import_device_1hz_motion_data', label: 'Device Motion (1Hz)' },
  { key: 'import_medication_inpatient_data', label: 'Medications' },
  { key: 'import_nursing_daily_reports_data', label: 'Nursing Reports' },
]

function CopyBtn({ text }) {
  const [copied, setCopied] = useState(false)
  const copy = () => {
    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }
  return (
    <button className="btn small outline ak-copy-btn" onClick={copy} title="Copy">
      {copied ? '✓' : (
        <svg viewBox="0 0 16 16" fill="currentColor" width="13" height="13">
          <path d="M4 2a2 2 0 00-2 2v8a2 2 0 002 2h5a2 2 0 002-2V7.414L8.586 5 7 3.414 5.586 2H4zm3 0v3h3l-3-3z" />
          <path d="M9 1H5a1 1 0 00-1 1v.5h5.5A2.5 2.5 0 0112 5v7h.5A1.5 1.5 0 0014 10.5v-5L10 1H9z" />
        </svg>
      )}
    </button>
  )
}

export default function ApiAccess() {
  const [keys, setKeys] = useState([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [label, setLabel] = useState('')
  const [newKey, setNewKey] = useState(null)
  const [error, setError] = useState('')
  const [previewTable, setPreviewTable] = useState(TABLES[0].key)
  const [deleting, setDeleting] = useState(null)

  useEffect(() => {
    listApiKeys()
      .then(r => setKeys(r.keys))
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  const handleGenerate = async () => {
    setGenerating(true)
    setError('')
    setNewKey(null)
    try {
      const res = await generateApiKey(label)
      setNewKey(res)
      setKeys(prev => [{ id: res.id, label: res.label, key_preview: `...${res.key.slice(-8)}`, created_at: res.created_at }, ...prev])
      setLabel('')
    } catch (e) {
      setError(e.message)
    }
    setGenerating(false)
  }

  const handleDelete = async (id) => {
    setDeleting(id)
    try {
      await deleteApiKey(id)
      setKeys(prev => prev.filter(k => k.id !== id))
    } catch (e) {
      setError(e.message)
    }
    setDeleting(null)
  }

  const exampleKey = newKey?.key || (keys.length ? `YOUR_API_KEY` : `YOUR_API_KEY`)

  return (
    <div className="page">
      <div className="page-top">
        <h1 className="page-title">API Access</h1>
        <p className="page-subtitle">Read harmonized data from external tools using API keys</p>
      </div>

      {error && <div className="banner err">{error}</div>}

      {/* New key reveal banner */}
      {newKey && (
        <div className="banner ok-banner ak-new-key-banner">
          <span>New key generated — copy it now, it won't be shown again:</span>
          <code className="ak-key-reveal">{newKey.key}</code>
          <CopyBtn text={newKey.key} />
        </div>
      )}

      <div className="ak-layout">
        {/* Left: key management */}
        <div className="ak-panel">
          <div className="ak-panel-header">
            <h3>API Keys</h3>
          </div>

          {/* Generate new key */}
          <div className="ak-generate">
            <input
              className="nf-input ak-label-input"
              placeholder="Label (optional)"
              value={label}
              onChange={e => setLabel(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && handleGenerate()}
            />
            <button className="btn primary small" onClick={handleGenerate} disabled={generating}>
              {generating ? 'Generating...' : '+ Generate New Key'}
            </button>
          </div>

          {/* Key list */}
          <div className="ak-key-list">
            {loading && <p className="ak-empty">Loading...</p>}
            {!loading && keys.length === 0 && <p className="ak-empty">No keys yet — generate one above</p>}
            {keys.map(k => (
              <div key={k.id} className="ak-key-row">
                <div className="ak-key-info">
                  <span className="ak-key-label">{k.label || <em>unlabelled</em>}</span>
                  <span className="ak-key-preview">{k.key_preview}</span>
                </div>
                <span className="ak-key-date">{new Date(k.created_at).toLocaleDateString()}</span>
                <button
                  className="btn small outline ak-delete-btn"
                  onClick={() => handleDelete(k.id)}
                  disabled={deleting === k.id}
                  title="Delete key"
                >
                  {deleting === k.id ? '…' : '✕'}
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Right: endpoint reference */}
        <div className="ak-panel ak-docs">
          <div className="ak-panel-header">
            <h3>Endpoints</h3>
          </div>

          <p className="ak-docs-desc">Pass your key as a query parameter or <code>Authorization: Bearer</code> header.</p>

          <div className="ak-endpoint-block">
            <div className="ak-endpoint-label">JSON</div>
            <div className="ak-endpoint-row">
              <code className="ak-endpoint-url">GET /api/data/{'{table}'}/?api_key=KEY</code>
              <CopyBtn text={`http://localhost:8000/api/data/${previewTable}/?api_key=${exampleKey}`} />
            </div>
            <div className="ak-endpoint-label" style={{ marginTop: 8 }}>CSV download</div>
            <div className="ak-endpoint-row">
              <code className="ak-endpoint-url">GET /api/data/{'{table}'}/?api_key=KEY&amp;format=csv</code>
              <CopyBtn text={`http://localhost:8000/api/data/${previewTable}/?api_key=${exampleKey}&format=csv`} />
            </div>
            <div className="ak-endpoint-label" style={{ marginTop: 8 }}>Pagination</div>
            <code className="ak-endpoint-url">?limit=1000&amp;offset=0 &nbsp;(max 10 000)</code>
          </div>

          {/* Table picker with copy-able URLs */}
          <div className="ak-table-list">
            {TABLES.map(t => (
              <div
                key={t.key}
                className={`ak-table-row ${previewTable === t.key ? 'active' : ''}`}
                onClick={() => setPreviewTable(t.key)}
              >
                <span className="ak-table-name">{t.label}</span>
                <span className="ak-table-key">{t.key}</span>
                <div className="ak-table-actions">
                  <CopyBtn text={dataEndpointUrl(t.key, exampleKey, 'json')} />
                  <a
                    className="btn small outline ak-dl-btn"
                    href={dataEndpointUrl(t.key, exampleKey, 'csv')}
                    target="_blank"
                    rel="noreferrer"
                    title="Download CSV"
                  >
                    CSV
                  </a>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
