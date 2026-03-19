import { useState, useEffect, useMemo } from 'react'
import { getImportLogs, getDbStats, getClinics, getLlmStatus, getErrorLog } from '../api'

const RUN_TYPE_COLORS = {
  'Error Pipeline': '#2563eb',
  'Verification': '#16a34a',
  'Cross-Validation': '#ca8a04',
  'Round-Trip Test': '#7c3aed',
  'Clinic Harmonization': '#0891b2',
  'File Upload': '#e85d04',
}

const TABLE_LABELS = {
  import_labs_data: 'Lab Results',
  import_icd10_data: 'ICD-10 / OPS',
  import_device_motion_data: 'Device Motion',
  import_device_1hz_motion_data: 'Device 1Hz',
  import_medication_inpatient_data: 'Medications',
  import_nursing_daily_reports_data: 'Nursing Reports',
  import_ac_data: 'epaAC Assessments',
  case_data: 'Case Data',
}

const STATUS_LABELS = { ok: 'Success', warning: 'Warning', error: 'Failed' }

export default function Analytics() {
  const [data, setData] = useState(null)
  const [dbStats, setDbStats] = useState(null)
  const [clinics, setClinics] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [llmStatus, setLlmStatus] = useState(null)
  const [errorCount, setErrorCount] = useState(null)
  const [expanded, setExpanded] = useState(null)
  const [filterRunType, setFilterRunType] = useState('')
  const [filterClinic, setFilterClinic] = useState('')
  const [filterStatus, setFilterStatus] = useState('')

  useEffect(() => { loadAll() }, [])

  const loadAll = async () => {
    setLoading(true)
    setError('')
    try {
      const [logsRes, statsRes, clinicsRes, llmRes, errRes] = await Promise.all([
        getImportLogs(), getDbStats(), getClinics(),
        getLlmStatus().catch(() => null),
        getErrorLog().catch(() => null),
      ])
      setData(logsRes)
      setDbStats(statsRes)
      setClinics(clinicsRes.clinics || [])
      setLlmStatus(llmRes)
      setErrorCount(errRes?.entries?.length ?? errRes?.count ?? (Array.isArray(errRes) ? errRes.length : null))
    } catch (e) {
      setError(e.message)
    }
    setLoading(false)
  }

  const logs = data?.logs || []
  const summary = data?.summary || {}

  const { totalClean, totalCorrupted } = useMemo(() => {
    let clean = 0, corrupted = 0
    logs.forEach(l => {
      if (l.details?.total_clean !== undefined) {
        clean += l.details.total_clean
        corrupted += l.details.total_corrupted || 0
      } else {
        clean += l.rows_inserted || 0
        corrupted += l.rows_failed || 0
      }
    })
    return { totalClean: clean, totalCorrupted: corrupted }
  }, [logs])
  const totalProcessed = totalClean + totalCorrupted

  const allClinics = useMemo(() => {
    const s = new Set()
    logs.forEach(l => { if (l.clinic_breakdown) Object.keys(l.clinic_breakdown).forEach(c => s.add(c)) })
    return Array.from(s).sort()
  }, [logs])

  const allRunTypes = useMemo(() => {
    const s = new Set()
    logs.forEach(l => s.add(l.run_type_label))
    return Array.from(s).sort()
  }, [logs])

  const filteredLogs = useMemo(() => {
    let result = logs
    if (filterRunType) result = result.filter(l => l.run_type_label === filterRunType)
    if (filterStatus) result = result.filter(l => l.status === filterStatus)
    if (filterClinic) result = result.filter(l => l.clinic_breakdown && Object.keys(l.clinic_breakdown).includes(filterClinic))
    return result
  }, [logs, filterRunType, filterStatus, filterClinic])

  const dbTableCounts = useMemo(() => {
    if (!dbStats) return {}
    const counts = {}
    for (const [key, val] of Object.entries(dbStats)) {
      if (val.count > 0) counts[TABLE_LABELS[key] || key] = val.count
    }
    return counts
  }, [dbStats])

  const totalDbRows = useMemo(() => {
    if (!dbStats) return 0
    return Object.values(dbStats).reduce((sum, v) => sum + (v.count || 0), 0)
  }, [dbStats])

  const cleanRate = totalProcessed > 0 ? ((totalClean / totalProcessed) * 100).toFixed(1) : null

  // Activity: rows inserted per day, last 14 days
  const activityTimeline = useMemo(() => {
    const byDate = {}
    logs.forEach(l => {
      const d = l.started_at.slice(0, 10)
      if (!byDate[d]) byDate[d] = { rows: 0, runs: 0 }
      byDate[d].rows += l.rows_inserted || 0
      byDate[d].runs += 1
    })
    const days = []
    for (let i = 13; i >= 0; i--) {
      const d = new Date()
      d.setDate(d.getDate() - i)
      const key = d.toISOString().slice(0, 10)
      const label = d.toLocaleDateString('en', { month: 'short', day: 'numeric' })
      days.push({ date: key, label, ...(byDate[key] || { rows: 0, runs: 0 }) })
    }
    return days
  }, [logs])

  // Pipeline performance per run type
  const pipelinePerf = useMemo(() => {
    const byType = {}
    logs.forEach(l => {
      if (!byType[l.run_type_label]) byType[l.run_type_label] = { count: 0, totalMs: 0, ok: 0, color: RUN_TYPE_COLORS[l.run_type_label] || '#6b7280' }
      byType[l.run_type_label].count++
      byType[l.run_type_label].totalMs += l.duration_ms || 0
      if (l.status === 'ok') byType[l.run_type_label].ok++
    })
    return Object.entries(byType).map(([type, s]) => ({
      type,
      count: s.count,
      avgMs: Math.round(s.totalMs / s.count),
      successRate: Math.round((s.ok / s.count) * 100),
      color: s.color,
    })).sort((a, b) => b.count - a.count)
  }, [logs])

  // Data freshness: last log date per table
  const tableFreshness = useMemo(() => {
    const lastSeen = {}
    logs.forEach(l => {
      (l.tables_affected || []).forEach(t => {
        if (!lastSeen[t] || l.started_at > lastSeen[t]) lastSeen[t] = l.started_at
      })
    })
    return Object.entries(TABLE_LABELS).map(([key, label]) => {
      const ts = lastSeen[key]
      const ageDays = ts ? (Date.now() - new Date(ts)) / 86400000 : null
      const status = ageDays === null ? 'never' : ageDays < 1 ? 'fresh' : ageDays < 7 ? 'recent' : 'stale'
      return { key, label, ts, ageDays, status }
    })
  }, [logs])

  return (
    <div className="page">
      <div className="page-top">
        <div className="an-page-header">
          <div>
            <h1 className="page-title">Analytics</h1>
            <p className="page-subtitle">Pipeline performance, data quality &amp; system health</p>
          </div>
          <button className="btn small outline" onClick={loadAll} disabled={loading}>
            {loading ? 'Refreshing...' : '↻ Refresh'}
          </button>
        </div>
      </div>

      {/* System Health Strip */}
      <div className="an-health-strip">
        <div className="an-health-item">
          <span className={`an-health-dot ${llmStatus?.available ? 'green' : llmStatus === null ? 'gray' : 'red'}`} />
          <span>LLM {llmStatus?.available ? `Online${llmStatus.model ? ` — ${llmStatus.model}` : ''}` : llmStatus === null ? 'Checking...' : 'Offline'}</span>
        </div>
        <div className="an-health-sep" />
        <div className="an-health-item">
          <span className={`an-health-dot ${errorCount > 0 ? 'orange' : errorCount === 0 ? 'green' : 'gray'}`} />
          <span>{errorCount === null ? 'Error log...' : `${errorCount} error${errorCount !== 1 ? 's' : ''} logged`}</span>
        </div>
        <div className="an-health-sep" />
        <div className="an-health-item">
          <span className="an-health-dot gray" />
          <span>Last run: {logs.length ? new Date(logs[0].started_at).toLocaleString() : '—'}</span>
        </div>
        <div className="an-health-sep" />
        <div className="an-health-item">
          <span className="an-health-dot gray" />
          <span>{summary.total_runs || 0} total pipeline runs</span>
        </div>
      </div>

      {error && <div className="banner err">{error}</div>}
      {loading && !data && <div className="loading-state"><div className="loader" /><p>Loading analytics...</p></div>}

      {data && (
        <>
          {/* ── KPI Cards ── */}
          <div className="an-kpi-grid">
            <KpiCard
              icon={<svg viewBox="0 0 20 20" fill="currentColor"><path d="M2 11a1 1 0 011-1h2a1 1 0 011 1v5a1 1 0 01-1 1H3a1 1 0 01-1-1v-5zM8 7a1 1 0 011-1h2a1 1 0 011 1v9a1 1 0 01-1 1H9a1 1 0 01-1-1V7zM14 4a1 1 0 011-1h2a1 1 0 011 1v12a1 1 0 01-1 1h-2a1 1 0 01-1-1V4z"/></svg>}
              label="Total Runs" value={summary.total_runs || 0} color="#2563eb" bg="#eff6ff"
            />
            <KpiCard
              icon={<svg viewBox="0 0 20 20" fill="currentColor"><path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd"/></svg>}
              label="Clean Rows" value={totalClean.toLocaleString()} color="#16a34a" bg="#f0fdf4"
            />
            <KpiCard
              icon={<svg viewBox="0 0 20 20" fill="currentColor"><path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd"/></svg>}
              label="Corrupted Rows" value={totalCorrupted.toLocaleString()} color="#dc2626" bg="#fef2f2"
            />
            <KpiCard
              icon={<svg viewBox="0 0 20 20" fill="currentColor"><path fillRule="evenodd" d="M12 7a1 1 0 110-2h5a1 1 0 011 1v5a1 1 0 11-2 0V8.414l-4.293 4.293a1 1 0 01-1.414 0L8 10.414l-4.293 4.293a1 1 0 01-1.414-1.414l5-5a1 1 0 011.414 0L11 10.586 14.586 7H12z" clipRule="evenodd"/></svg>}
              label="Clean Rate" value={cleanRate !== null ? `${cleanRate}%` : '—'} color="#0891b2" bg="#ecfeff"
            />
            <KpiCard
              icon={<svg viewBox="0 0 20 20" fill="currentColor"><path d="M3 12v3c0 1.657 3.134 3 7 3s7-1.343 7-3v-3c0 1.657-3.134 3-7 3s-7-1.343-7-3z"/><path d="M3 7v3c0 1.657 3.134 3 7 3s7-1.343 7-3V7c0 1.657-3.134 3-7 3S3 8.657 3 7z"/><path d="M17 5c0 1.657-3.134 3-7 3S3 6.657 3 5s3.134-3 7-3 7 1.343 7 3z"/></svg>}
              label="Total DB Rows" value={totalDbRows.toLocaleString()} color="#7c3aed" bg="#f5f3ff"
            />
          </div>

          {/* ── Charts Row ── */}
          <div className="an-charts-row">
            <div className="an-card">
              <div className="an-section-title">Data Quality</div>
              <div className="an-quality-body">
                <RingChart clean={totalClean} corrupted={totalCorrupted} />
                <div className="an-quality-legend">
                  <div className="an-legend-row">
                    <span className="an-legend-dot" style={{ background: '#16a34a' }} />
                    <span className="an-legend-label">Clean</span>
                    <strong className="an-legend-val">{totalClean.toLocaleString()}</strong>
                  </div>
                  <div className="an-legend-row">
                    <span className="an-legend-dot" style={{ background: '#dc2626' }} />
                    <span className="an-legend-label">Corrupted</span>
                    <strong className="an-legend-val">{totalCorrupted.toLocaleString()}</strong>
                  </div>
                  {cleanRate !== null && (
                    <div className="an-quality-rate">{cleanRate}%</div>
                  )}
                </div>
              </div>
            </div>

            <div className="an-card">
              <div className="an-section-title">Runs by Type</div>
              <div className="an-bar-list">
                {(() => {
                  const entries = Object.entries(summary.run_type_counts || {})
                  if (!entries.length) return <div className="empty-msg">No runs recorded yet</div>
                  const max = Math.max(...entries.map(([, v]) => v), 1)
                  return entries.sort((a, b) => b[1] - a[1]).map(([type, count]) => (
                    <div key={type} className="an-bar-row">
                      <div className="an-bar-label-col">
                        <span className="an-bar-dot" style={{ background: RUN_TYPE_COLORS[type] || '#6b7280' }} />
                        <span className="an-bar-label">{type}</span>
                      </div>
                      <div className="an-bar-track">
                        <div className="an-bar-fill" style={{ width: `${(count / max) * 100}%`, background: RUN_TYPE_COLORS[type] || '#6b7280' }} />
                      </div>
                      <span className="an-bar-val">{count}</span>
                    </div>
                  ))
                })()}
              </div>
            </div>

            <div className="an-card">
              <div className="an-section-title">Database Tables</div>
              <div className="an-bar-list">
                {(() => {
                  const entries = Object.entries(dbTableCounts)
                  if (!entries.length) return <div className="empty-msg">No data in database yet</div>
                  const max = Math.max(...entries.map(([, v]) => v), 1)
                  return entries.sort((a, b) => b[1] - a[1]).map(([name, count]) => (
                    <div key={name} className="an-bar-row">
                      <div className="an-bar-label-col">
                        <span className="an-bar-dot" style={{ background: '#2563eb' }} />
                        <span className="an-bar-label">{name}</span>
                      </div>
                      <div className="an-bar-track">
                        <div className="an-bar-fill" style={{ width: `${(count / max) * 100}%`, background: '#2563eb' }} />
                      </div>
                      <span className="an-bar-val">{count.toLocaleString()}</span>
                    </div>
                  ))
                })()}
              </div>
            </div>
          </div>

          {/* ── Activity Timeline ── */}
          <div className="an-card an-timeline-card">
            <div className="an-section-title">Activity — Last 14 Days</div>
            <div className="an-timeline">
              {(() => {
                const max = Math.max(...activityTimeline.map(d => d.rows), 1)
                return activityTimeline.map(d => (
                  <div key={d.date} className="an-timeline-col" title={`${d.date}\n${d.rows.toLocaleString()} rows inserted\n${d.runs} run${d.runs !== 1 ? 's' : ''}`}>
                    <div className="an-timeline-bar-wrap">
                      <div
                        className="an-timeline-bar"
                        style={{ height: d.rows > 0 ? `${Math.max((d.rows / max) * 100, 6)}%` : '0%' }}
                      />
                    </div>
                    <div className="an-timeline-label">{d.label}</div>
                  </div>
                ))
              })()}
            </div>
          </div>

          {/* ── Pipeline Performance + Data Freshness ── */}
          <div className="an-two-col">
            <div className="an-card">
              <div className="an-section-title">Pipeline Performance</div>
              {pipelinePerf.length === 0
                ? <div className="empty-msg">No runs recorded yet</div>
                : (
                  <table className="an-perf-table">
                    <thead>
                      <tr>
                        <th>Run Type</th>
                        <th>Runs</th>
                        <th>Avg Duration</th>
                        <th>Success</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pipelinePerf.map(p => (
                        <tr key={p.type}>
                          <td>
                            <div className="an-perf-type">
                              <span className="an-bar-dot" style={{ background: p.color }} />
                              {p.type}
                            </div>
                          </td>
                          <td>{p.count}</td>
                          <td>{p.avgMs >= 1000 ? `${(p.avgMs / 1000).toFixed(1)}s` : `${p.avgMs}ms`}</td>
                          <td>
                            <div className="an-perf-rate">
                              <div className="an-bar-track">
                                <div className="an-bar-fill" style={{ width: `${p.successRate}%`, background: p.successRate >= 90 ? 'var(--green)' : p.successRate >= 70 ? 'var(--yellow)' : 'var(--red)' }} />
                              </div>
                              <span className="an-perf-pct">{p.successRate}%</span>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )
              }
            </div>

            <div className="an-card">
              <div className="an-section-title">Data Freshness</div>
              <div className="an-freshness-list">
                {tableFreshness.map(t => (
                  <div key={t.key} className="an-freshness-row">
                    <span className={`an-freshness-dot ${t.status}`} />
                    <span className="an-freshness-label">{t.label}</span>
                    <span className="an-freshness-age">
                      {t.status === 'never' ? 'No data'
                        : t.status === 'fresh' ? 'Today'
                        : t.ageDays < 1 ? 'Today'
                        : t.ageDays < 2 ? 'Yesterday'
                        : `${Math.floor(t.ageDays)}d ago`}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* ── Clinic Performance ── */}
          {clinics.length > 0 && (
            <div className="an-card an-clinic-card">
              <div className="an-section-title">Clinic Performance</div>
              <div className="tbl-wrap">
                <table className="tbl">
                  <thead>
                    <tr>
                      <th>Clinic</th>
                      <th>Total Rows</th>
                      <th>Clean</th>
                      <th>Corrupted</th>
                      <th>Clean Rate</th>
                      <th>Files</th>
                      <th>Last Seen</th>
                    </tr>
                  </thead>
                  <tbody>
                    {clinics.map(c => {
                      const tot = c.total_rows || 0
                      const pct = tot > 0 ? (c.clean_rows / tot) * 100 : null
                      return (
                        <tr key={c.id}>
                          <td>
                            <strong>{c.name}</strong>
                            {c.clinic_key && <code style={{ marginLeft: 8 }}>{c.clinic_key}</code>}
                          </td>
                          <td>{tot.toLocaleString()}</td>
                          <td style={{ color: 'var(--green)', fontWeight: 600 }}>{(c.clean_rows || 0).toLocaleString()}</td>
                          <td style={{ color: c.corrupted_rows > 0 ? 'var(--orange)' : undefined }}>{(c.corrupted_rows || 0).toLocaleString()}</td>
                          <td>
                            {pct !== null ? (
                              <div className="mini-bar-wrap">
                                <div className="mini-bar-track" style={{ width: 80 }}>
                                  <div className="mini-bar" style={{ width: `${pct}%`, background: pct >= 99 ? 'var(--green)' : pct >= 80 ? 'var(--yellow)' : 'var(--red)' }} />
                                </div>
                                <span>{pct.toFixed(1)}%</span>
                              </div>
                            ) : '—'}
                          </td>
                          <td>{c.files_imported || 0}</td>
                          <td style={{ fontSize: 11, color: 'var(--text3)' }}>{c.last_seen ? new Date(c.last_seen).toLocaleDateString() : '—'}</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* ── Import History ── */}
          <div className="an-history-section">
            <div className="an-history-header">
              <h2 className="an-history-title">Import History</h2>
              <div className="nf-filters">
                <select className="nf-select" value={filterRunType} onChange={e => setFilterRunType(e.target.value)}>
                  <option value="">All types</option>
                  {allRunTypes.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
                <select className="nf-select" value={filterStatus} onChange={e => setFilterStatus(e.target.value)}>
                  <option value="">All statuses</option>
                  <option value="ok">Success</option>
                  <option value="warning">Warning</option>
                  <option value="error">Failed</option>
                </select>
                {allClinics.length > 0 && (
                  <select className="nf-select" value={filterClinic} onChange={e => setFilterClinic(e.target.value)}>
                    <option value="">All clinics</option>
                    {allClinics.map(c => <option key={c} value={c}>{c}</option>)}
                  </select>
                )}
                {(filterRunType || filterStatus || filterClinic) && (
                  <button className="btn small outline" onClick={() => { setFilterRunType(''); setFilterStatus(''); setFilterClinic('') }}>Clear</button>
                )}
              </div>
            </div>

            {filteredLogs.length === 0 && (
              <div className="an-empty-state">
                {logs.length === 0 ? 'No imports recorded yet. Upload files and save to database to see results here.' : 'No logs match the current filters.'}
              </div>
            )}

            <div className="an-log-list">
              {filteredLogs.map(log => {
                const isOpen = expanded === log.id
                const total = log.rows_inserted + log.rows_failed
                const pct = total > 0 ? Math.round((log.rows_inserted / total) * 100) : 100
                const dateStr = new Date(log.started_at).toLocaleString()
                const durationStr = log.duration_ms > 1000 ? `${(log.duration_ms / 1000).toFixed(1)}s` : `${log.duration_ms}ms`
                const typeColor = RUN_TYPE_COLORS[log.run_type_label] || '#6b7280'

                return (
                  <div key={log.id} className={`an-log-card${isOpen ? ' open' : ''}`}>
                    <div className="an-log-header" onClick={() => setExpanded(isOpen ? null : log.id)}>
                      <div className="an-log-type-bar" style={{ background: typeColor }} />
                      <div className="an-log-main">
                        <div className="an-log-title-row">
                          <span className="an-log-type">{log.run_type_label}</span>
                          <span className="an-log-date">{dateStr}</span>
                        </div>
                        <div className="an-log-badges">
                          <span className={`an-badge ${log.status === 'ok' ? 'green' : log.status === 'warning' ? 'yellow' : 'red'}`}>
                            {STATUS_LABELS[log.status] || log.status}
                          </span>
                          {log.rows_inserted > 0 && <span className="an-badge green">{log.rows_inserted.toLocaleString()} clean</span>}
                          {log.rows_failed > 0 && <span className="an-badge red">{log.rows_failed.toLocaleString()} rejected</span>}
                          <span className="an-badge gray">{durationStr}</span>
                          {total > 0 && (
                            <div className="an-log-mini-bar">
                              <div className="an-log-mini-fill" style={{ width: `${pct}%` }} />
                            </div>
                          )}
                          <span className="an-log-chevron">{isOpen ? '▲' : '▼'}</span>
                        </div>
                      </div>
                    </div>

                    {isOpen && (
                      <div className="an-log-body">
                        <div className="an-log-stats">
                          <div className="an-log-stat"><span>Type</span><strong>{log.run_type_label}</strong></div>
                          <div className="an-log-stat"><span>Started</span><strong>{dateStr}</strong></div>
                          <div className="an-log-stat"><span>Duration</span><strong>{durationStr}</strong></div>
                          <div className="an-log-stat"><span>Clean</span><strong style={{ color: 'var(--green)' }}>{log.rows_inserted.toLocaleString()}</strong></div>
                          <div className="an-log-stat"><span>Rejected</span><strong style={{ color: log.rows_failed > 0 ? 'var(--red)' : undefined }}>{log.rows_failed.toLocaleString()}</strong></div>
                          {total > 0 && <div className="an-log-stat"><span>Clean Rate</span><strong>{pct}%</strong></div>}
                          {log.files_processed > 0 && <div className="an-log-stat"><span>Files</span><strong>{log.files_processed}</strong></div>}
                        </div>

                        {total > 0 && (
                          <div className="an-log-bar-wrap">
                            <div className="an-log-bar">
                              <div className="an-log-bar-fill green" style={{ width: `${pct}%` }} />
                              {log.rows_failed > 0 && <div className="an-log-bar-fill red" style={{ width: `${100 - pct}%` }} />}
                            </div>
                            <span className="an-log-bar-label">{log.rows_inserted.toLocaleString()} / {total.toLocaleString()} rows clean</span>
                          </div>
                        )}

                        {log.clinic_breakdown && Object.keys(log.clinic_breakdown).length > 0 && (
                          <div className="an-log-section">
                            <div className="an-log-section-title">Clinic Breakdown</div>
                            <div className="an-tag-list">
                              {Object.entries(log.clinic_breakdown).map(([clinic, info]) => (
                                <span key={clinic} className="an-tag blue">
                                  {clinic}: {info.inserted} rows{info.tables?.length > 0 && ` (${info.tables.join(', ')})`}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {log.tables_affected?.length > 0 && (
                          <div className="an-log-section">
                            <div className="an-log-section-title">Tables Affected</div>
                            <div className="an-tag-list">
                              {log.tables_affected.map(t => (
                                <span key={t} className="an-tag gray">{TABLE_LABELS[t] || t}</span>
                              ))}
                            </div>
                          </div>
                        )}

                        {log.details?.per_table?.length > 0 && (
                          <div className="an-log-section">
                            <div className="an-log-section-title">Per-Table Breakdown</div>
                            <div className="tbl-wrap">
                              <table className="tbl">
                                <thead><tr><th>Table</th><th>Inserted</th><th>Rejected</th><th>Rate</th></tr></thead>
                                <tbody>
                                  {log.details.per_table.map((t, i) => {
                                    const tTotal = (t.inserted || 0) + (t.failed || 0)
                                    const tPct = tTotal > 0 ? Math.round((t.inserted / tTotal) * 100) : 100
                                    return (
                                      <tr key={i}>
                                        <td><strong>{t.label || t.table}</strong></td>
                                        <td>{(t.inserted || 0).toLocaleString()}</td>
                                        <td style={{ color: t.failed > 0 ? 'var(--orange)' : undefined }}>{t.failed || 0}</td>
                                        <td>
                                          <div className="mini-bar-wrap">
                                            <div className="mini-bar-track">
                                              <div className="mini-bar" style={{ width: `${tPct}%`, background: tPct >= 99 ? 'var(--green)' : tPct >= 80 ? 'var(--yellow)' : 'var(--red)' }} />
                                            </div>
                                            <span>{tPct}%</span>
                                          </div>
                                        </td>
                                      </tr>
                                    )
                                  })}
                                </tbody>
                              </table>
                            </div>
                          </div>
                        )}

                        {log.details?.tables?.length > 0 && (
                          <div className="an-log-section">
                            <div className="an-log-section-title">Verification Results</div>
                            <div className="tbl-wrap">
                              <table className="tbl">
                                <thead><tr><th>Table</th><th>Accuracy</th><th>Wrong Cells</th></tr></thead>
                                <tbody>
                                  {log.details.tables.map((t, i) => (
                                    <tr key={i}>
                                      <td><strong>{t.label || t.table}</strong></td>
                                      <td>
                                        <span className={`an-accuracy-badge ${t.accuracy >= 99 ? 'high' : t.accuracy >= 90 ? 'med' : 'low'}`}>
                                          {t.accuracy}%
                                        </span>
                                      </td>
                                      <td style={{ color: t.wrong_cells > 0 ? 'var(--orange)' : undefined }}>{t.wrong_cells}</td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          </div>
                        )}

                        {log.details?.score !== undefined && log.run_type === 'cross_validation' && (
                          <div className="an-log-section">
                            <div className="an-log-section-title">Cross-Validation Summary</div>
                            <div className="an-log-stats">
                              <div className="an-log-stat"><span>Score</span><strong>{log.details.score}%</strong></div>
                              <div className="an-log-stat"><span>Passed</span><strong style={{ color: 'var(--green)' }}>{log.details.passed}</strong></div>
                              <div className="an-log-stat"><span>Failed</span><strong style={{ color: 'var(--red)' }}>{log.details.failed}</strong></div>
                              <div className="an-log-stat"><span>Total Checks</span><strong>{log.details.total_checks}</strong></div>
                            </div>
                          </div>
                        )}

                        {log.details?.accuracy !== undefined && log.run_type === 'roundtrip' && (
                          <div className="an-log-section">
                            <div className="an-log-section-title">Round-Trip Results</div>
                            <div className="an-log-stats">
                              <div className="an-log-stat"><span>Cell Accuracy</span><strong>{log.details.accuracy}%</strong></div>
                              <div className="an-log-stat"><span>Tables Passed</span><strong>{log.details.tables_passed}/{log.details.tables_total}</strong></div>
                              <div className="an-log-stat"><span>All Passed</span><strong style={{ color: log.details.all_passed ? 'var(--green)' : 'var(--red)' }}>{log.details.all_passed ? 'Yes' : 'No'}</strong></div>
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        </>
      )}
    </div>
  )
}

function KpiCard({ icon, label, value, color, bg }) {
  return (
    <div className="an-kpi-card">
      <div className="an-kpi-icon" style={{ background: bg, color }}>
        {icon}
      </div>
      <div className="an-kpi-body">
        <div className="an-kpi-val">{value}</div>
        <div className="an-kpi-lbl">{label}</div>
      </div>
    </div>
  )
}

function RingChart({ clean, corrupted }) {
  const total = clean + corrupted
  if (total === 0) {
    return (
      <svg viewBox="0 0 120 120" className="ring-svg">
        <circle cx="60" cy="60" r="50" fill="none" stroke="#e5e7eb" strokeWidth="14" />
        <text x="60" y="60" textAnchor="middle" dominantBaseline="central" className="ring-pct">--</text>
      </svg>
    )
  }
  const pct = (clean / total) * 100
  const circumference = 2 * Math.PI * 50
  const cleanLen = (pct / 100) * circumference
  const corruptLen = circumference - cleanLen
  return (
    <svg viewBox="0 0 120 120" className="ring-svg">
      <circle cx="60" cy="60" r="50" fill="none" stroke="#f3f4f6" strokeWidth="14" />
      <circle cx="60" cy="60" r="50" fill="none" stroke="#16a34a" strokeWidth="14"
        strokeDasharray={`${cleanLen} ${corruptLen}`}
        strokeDashoffset={circumference * 0.25}
        strokeLinecap="round"
        style={{ transition: 'stroke-dasharray 0.6s ease' }}
      />
      {corrupted > 0 && (
        <circle cx="60" cy="60" r="50" fill="none" stroke="#dc2626" strokeWidth="14"
          strokeDasharray={`${corruptLen} ${cleanLen}`}
          strokeDashoffset={circumference * 0.25 - cleanLen}
          strokeLinecap="round"
          style={{ transition: 'stroke-dasharray 0.6s ease' }}
        />
      )}
      <text x="60" y="60" textAnchor="middle" dominantBaseline="central" className="ring-pct">
        {pct.toFixed(0)}%
      </text>
    </svg>
  )
}
