import { useState, useEffect, useCallback } from 'react'
import { getErrorLog, clearErrorLog } from '../api'

const LEVEL_COLOR = { error: 'red', warning: 'orange', info: 'blue' }
const SOURCE_COLOR = { backend: '#a78bfa', frontend: '#38bdf8' }

export default function ErrorLogViewer({ onCountChange }) {
  const [entries, setEntries] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [expanded, setExpanded] = useState(null)
  const [sourceFilter, setSourceFilter] = useState('')
  const [levelFilter, setLevelFilter] = useState('')
  const [clearing, setClearing] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await getErrorLog({ source: sourceFilter })
      setEntries(res.errors)
      setTotal(res.total)
      onCountChange?.(res.total)
    } catch {}
    setLoading(false)
  }, [sourceFilter, onCountChange])

  useEffect(() => { load() }, [load])

  const handleClear = async () => {
    if (!window.confirm('Clear all error logs? This cannot be undone.')) return
    setClearing(true)
    try {
      await clearErrorLog()
      setEntries([])
      setTotal(0)
      onCountChange?.(0)
    } catch {}
    setClearing(false)
  }

  const filtered = levelFilter ? entries.filter(e => e.level === levelFilter) : entries

  return (
    <div className="page">
      <div className="page-top">
        <h1 className="page-title">Error Log</h1>
        <p className="page-subtitle">Persistent log of frontend and backend errors across sessions</p>
      </div>

      <div className="el-toolbar">
        <div className="el-filters">
          <select className="nf-select" value={sourceFilter} onChange={e => setSourceFilter(e.target.value)}>
            <option value="">All sources</option>
            <option value="frontend">Frontend</option>
            <option value="backend">Backend</option>
          </select>
          <select className="nf-select" value={levelFilter} onChange={e => setLevelFilter(e.target.value)}>
            <option value="">All levels</option>
            <option value="error">Errors</option>
            <option value="warning">Warnings</option>
          </select>
          <button className="btn small outline" onClick={load}>Refresh</button>
        </div>
        <div className="el-toolbar-right">
          <span className="el-total">{total} total</span>
          <button className="btn small outline" onClick={handleClear} disabled={clearing || !total}>
            {clearing ? 'Clearing…' : 'Clear All'}
          </button>
        </div>
      </div>

      {loading ? (
        <div className="loading-state"><div className="loader" /><p>Loading…</p></div>
      ) : filtered.length === 0 ? (
        <div className="el-empty">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" width="40" height="40">
            <path d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <p>No errors logged{levelFilter || sourceFilter ? ' matching filters' : ' — all clear!'}</p>
        </div>
      ) : (
        <div className="el-list">
          {filtered.map(entry => (
            <div key={entry.id} className={`el-entry ${entry.level}`}>
              <div className="el-entry-header" onClick={() => setExpanded(expanded === entry.id ? null : entry.id)}>
                <div className="el-entry-meta">
                  <span className="el-badge" style={{ background: SOURCE_COLOR[entry.source] || '#888' }}>
                    {entry.source}
                  </span>
                  <span className={`el-level ${entry.level}`}>{entry.level}</span>
                  {entry.path && <code className="el-path">{entry.path}</code>}
                </div>
                <span className="el-date">
                  {new Date(entry.created_at).toLocaleString()}
                </span>
                <span className="el-chevron">{expanded === entry.id ? '▲' : '▼'}</span>
              </div>
              <div className="el-message">{entry.message}</div>
              {expanded === entry.id && entry.detail && Object.keys(entry.detail).length > 0 && (
                <div className="el-detail">
                  <pre className="el-detail-pre">
                    {typeof entry.detail === 'object'
                      ? JSON.stringify(entry.detail, null, 2)
                      : String(entry.detail)}
                  </pre>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
