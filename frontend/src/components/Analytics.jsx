import { useState, useEffect, useMemo } from 'react'
import { getImportLogs, getDbStats, getClinics } from '../api'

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

const STATUS_LABELS = {
  ok: 'Success',
  warning: 'Warning',
  error: 'Failed',
}

export default function Analytics() {
  const [data, setData] = useState(null)
  const [dbStats, setDbStats] = useState(null)
  const [clinics, setClinics] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [expanded, setExpanded] = useState(null)
  // Filters
  const [filterRunType, setFilterRunType] = useState('')
  const [filterClinic, setFilterClinic] = useState('')
  const [filterStatus, setFilterStatus] = useState('')

  useEffect(() => {
    loadAll()
  }, [])

  const loadAll = async () => {
    setLoading(true)
    setError('')
    try {
      const [logsRes, statsRes, clinicsRes] = await Promise.all([getImportLogs(), getDbStats(), getClinics()])
      setData(logsRes)
      setDbStats(statsRes)
      setClinics(clinicsRes.clinics || [])
    } catch (e) {
      setError(e.message)
    }
    setLoading(false)
  }

  const logs = data?.logs || []
  const summary = data?.summary || {}

  // Compute clean vs corrupted from log details
  const { totalClean, totalCorrupted } = useMemo(() => {
    let clean = 0, corrupted = 0
    logs.forEach(l => {
      if (l.details?.total_clean !== undefined) {
        clean += l.details.total_clean
        corrupted += l.details.total_corrupted || 0
      } else {
        // Fallback: rows_inserted = clean, rows_failed = corrupted
        clean += l.rows_inserted || 0
        corrupted += l.rows_failed || 0
      }
    })
    return { totalClean: clean, totalCorrupted: corrupted }
  }, [logs])
  const totalProcessed = totalClean + totalCorrupted

  // Extract unique clinics from logs
  const allClinics = useMemo(() => {
    const clinics = new Set()
    logs.forEach(l => {
      if (l.clinic_breakdown) {
        Object.keys(l.clinic_breakdown).forEach(c => clinics.add(c))
      }
    })
    return Array.from(clinics).sort()
  }, [logs])

  // Extract unique run types
  const allRunTypes = useMemo(() => {
    const types = new Set()
    logs.forEach(l => types.add(l.run_type_label))
    return Array.from(types).sort()
  }, [logs])

  // Filtered logs
  const filteredLogs = useMemo(() => {
    let result = logs
    if (filterRunType) result = result.filter(l => l.run_type_label === filterRunType)
    if (filterStatus) result = result.filter(l => l.status === filterStatus)
    if (filterClinic) {
      result = result.filter(l =>
        l.clinic_breakdown && Object.keys(l.clinic_breakdown).includes(filterClinic)
      )
    }
    return result
  }, [logs, filterRunType, filterStatus, filterClinic])

  // DB table counts for the "Tables Populated" chart
  const dbTableCounts = useMemo(() => {
    if (!dbStats) return {}
    const counts = {}
    for (const [key, val] of Object.entries(dbStats)) {
      if (val.count > 0) {
        counts[TABLE_LABELS[key] || key] = val.count
      }
    }
    return counts
  }, [dbStats])

  // Total DB rows
  const totalDbRows = useMemo(() => {
    if (!dbStats) return 0
    return Object.values(dbStats).reduce((sum, v) => sum + (v.count || 0), 0)
  }, [dbStats])

  return (
    <div className="page">
      <div className="page-top">
        <h1 className="page-title">Analytics Dashboard</h1>
        <p className="page-subtitle">Import history, data quality overview, and pipeline run statistics</p>
      </div>
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 12 }}>
        <button className="btn small outline" onClick={loadAll} disabled={loading}>
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      {error && <div className="banner err">{error}</div>}

      {loading && !data && (
        <div className="loading-state">
          <div className="loader" />
          <p>Loading analytics data...</p>
        </div>
      )}

      {data && (
        <>
          {/* ── Top Metrics ── */}
          <div className="nf-stats-bar" style={{ marginBottom: 20 }}>
            <div className="nf-stat"><span className="nf-stat-val">{summary.total_runs || 0}</span><span className="nf-stat-lbl">Total Runs</span></div>
            <div className="nf-stat green"><span className="nf-stat-val">{totalClean.toLocaleString()}</span><span className="nf-stat-lbl">Clean Rows</span></div>
            <div className="nf-stat red"><span className="nf-stat-val">{totalCorrupted.toLocaleString()}</span><span className="nf-stat-lbl">Corrupted Rows</span></div>
            <div className="nf-stat"><span className="nf-stat-val">{totalProcessed > 0 ? ((totalClean / totalProcessed) * 100).toFixed(1) + '%' : '--'}</span><span className="nf-stat-lbl">Clean Rate</span></div>
            <div className="nf-stat"><span className="nf-stat-val">{totalDbRows.toLocaleString()}</span><span className="nf-stat-lbl">Total DB Rows</span></div>
          </div>

          {/* ── Charts Row ── */}
          <div className="charts-row">
            {/* Success / Rejected ring */}
            <div className="chart-card">
              <h3>Data Quality</h3>
              <div className="ring-container">
                <RingChart clean={totalClean} corrupted={totalCorrupted} />
                <div className="ring-legend">
                  <div className="legend-item">
                    <span className="legend-dot" style={{ background: '#16a34a' }} />
                    <span>Clean</span>
                    <strong>{totalClean.toLocaleString()}</strong>
                  </div>
                  <div className="legend-item">
                    <span className="legend-dot" style={{ background: '#dc2626' }} />
                    <span>Corrupted</span>
                    <strong>{totalCorrupted.toLocaleString()}</strong>
                  </div>
                </div>
              </div>
            </div>

            {/* Run type distribution */}
            <div className="chart-card">
              <h3>Runs by Type</h3>
              <div className="bar-chart">
                {Object.entries(summary.run_type_counts || {}).map(([type, count]) => {
                  const maxCount = Math.max(...Object.values(summary.run_type_counts || {}), 1)
                  return (
                    <div key={type} className="bar-row">
                      <span className="bar-label">{type}</span>
                      <div className="bar-track">
                        <div className="bar-fill" style={{ width: `${(count / maxCount) * 100}%`, background: RUN_TYPE_COLORS[type] || '#6b7280' }} />
                      </div>
                      <span className="bar-count">{count}</span>
                    </div>
                  )
                })}
                {Object.keys(summary.run_type_counts || {}).length === 0 && (
                  <div className="empty-msg">No runs recorded yet</div>
                )}
              </div>
            </div>

            {/* Tables Populated — from live DB stats */}
            <div className="chart-card">
              <h3>Database Tables</h3>
              <div className="bar-chart">
                {(() => {
                  const entries = Object.entries(dbTableCounts)
                  if (entries.length === 0) return <div className="empty-msg">No data in database yet</div>
                  const max = Math.max(...entries.map(([, v]) => v), 1)
                  return entries.sort((a, b) => b[1] - a[1]).map(([name, count]) => (
                    <div key={name} className="bar-row">
                      <span className="bar-label">{name}</span>
                      <div className="bar-track">
                        <div className="bar-fill" style={{ width: `${(count / max) * 100}%`, background: '#2563eb' }} />
                      </div>
                      <span className="bar-count">{count.toLocaleString()}</span>
                    </div>
                  ))
                })()}
              </div>
            </div>
          </div>

          {/* ── Clinic Breakdown ── */}
          {clinics.length > 0 && (
            <div className="chart-card" style={{ marginTop: 20 }}>
              <h3 style={{ marginBottom: 12 }}>Clinic Breakdown</h3>
              <div style={{ overflowX: 'auto' }}>
                <table className="tbl compact" style={{ width: '100%' }}>
                  <thead>
                    <tr>
                      <th>Key</th>
                      <th>Name</th>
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
                      const pct = tot > 0 ? ((c.clean_rows / tot) * 100).toFixed(1) : null
                      return (
                        <tr key={c.id}>
                          <td><code>{c.clinic_key || '—'}</code></td>
                          <td><strong>{c.name}</strong></td>
                          <td>{tot.toLocaleString()}</td>
                          <td className="ok">{(c.clean_rows || 0).toLocaleString()}</td>
                          <td className={c.corrupted_rows > 0 ? 'warn' : ''}>{(c.corrupted_rows || 0).toLocaleString()}</td>
                          <td>
                            {pct !== null ? (
                              <div className="mini-bar-wrap">
                                <div className="mini-bar-track">
                                  <div className="mini-bar" style={{ width: `${pct}%`, background: pct >= 99 ? 'var(--green)' : pct >= 80 ? 'var(--yellow)' : 'var(--red)' }} />
                                </div>
                                <span>{pct}%</span>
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

          {/* ── Filters ── */}
          <div className="nf-toolbar" style={{ marginTop: 24 }}>
            <h2 style={{ margin: 0, fontSize: 16 }}>Import History</h2>
            <div className="nf-filters">
              <select className="nf-select" value={filterRunType} onChange={e => setFilterRunType(e.target.value)}>
                <option value="">All run types</option>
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
            <div className="empty-msg" style={{ padding: 24, textAlign: 'center' }}>
              {logs.length === 0
                ? 'No imports recorded yet. Upload files and save to database to see results here.'
                : 'No logs match the current filters.'}
            </div>
          )}

          <div className="analytics-log-list">
            {filteredLogs.map(log => {
              const isOpen = expanded === log.id
              const statusClass = log.status === 'ok' ? 'ok' : log.status === 'warning' ? 'warn' : 'failed'
              const total = log.rows_inserted + log.rows_failed
              const pct = total > 0 ? ((log.rows_inserted / total) * 100).toFixed(0) : '100'
              const dateStr = new Date(log.started_at).toLocaleString()
              const durationStr = log.duration_ms > 1000
                ? `${(log.duration_ms / 1000).toFixed(1)}s`
                : `${log.duration_ms}ms`

              return (
                <div key={log.id} className="result-card">
                  <div className="result-header" onClick={() => setExpanded(isOpen ? null : log.id)}>
                    <div className="result-title">
                      <span className="log-type-dot" style={{ background: RUN_TYPE_COLORS[log.run_type_label] || '#6b7280' }} />
                      <h3>{log.run_type_label}</h3>
                      <span className="result-total">{dateStr}</span>
                    </div>
                    <div className="result-badges">
                      <span className={`badge ${statusClass}`}>
                        {STATUS_LABELS[log.status] || log.status}
                      </span>
                      {log.rows_inserted > 0 && (
                        <span className="badge ok">{log.rows_inserted.toLocaleString()} clean</span>
                      )}
                      {log.rows_failed > 0 && (
                        <span className="badge failed">{log.rows_failed.toLocaleString()} corrupted</span>
                      )}
                      <span className="badge info">{durationStr}</span>
                      <span className="chevron">{isOpen ? '\u25B2' : '\u25BC'}</span>
                    </div>
                  </div>

                  {isOpen && (
                    <div className="result-detail">
                      <div className="detail-stats">
                        <div><strong>Run type:</strong> {log.run_type_label}</div>
                        <div><strong>Started:</strong> {dateStr}</div>
                        <div><strong>Duration:</strong> {durationStr}</div>
                        <div><strong>Status:</strong> {STATUS_LABELS[log.status] || log.status}</div>
                        <div><strong>Clean rows:</strong> {log.rows_inserted.toLocaleString()}</div>
                        <div><strong>Corrupted rows:</strong> {log.rows_failed.toLocaleString()}</div>
                        {total > 0 && <div><strong>Clean rate:</strong> {pct}%</div>}
                        {log.files_processed > 0 && <div><strong>Files processed:</strong> {log.files_processed}</div>}
                      </div>

                      {total > 0 && (
                        <div className="accuracy-bar-wrap">
                          <div className="accuracy-bar">
                            <div className="accuracy-fill ok" style={{ width: `${pct}%` }} />
                            {log.rows_failed > 0 && (
                              <div className="accuracy-fill bad" style={{ width: `${100 - pct}%` }} />
                            )}
                          </div>
                          <span className="accuracy-text">
                            {log.rows_inserted.toLocaleString()} / {total.toLocaleString()} rows clean
                          </span>
                        </div>
                      )}

                      {/* Clinic breakdown */}
                      {log.clinic_breakdown && Object.keys(log.clinic_breakdown).length > 0 && (
                        <div className="detail-section">
                          <h4>Clinic Breakdown</h4>
                          <div className="file-list">
                            {Object.entries(log.clinic_breakdown).map(([clinic, info]) => (
                              <span key={clinic} className="file-tag clean-tag">
                                {clinic}: {info.inserted} rows
                                {info.tables?.length > 0 && ` (${info.tables.join(', ')})`}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {log.tables_affected?.length > 0 && (
                        <div className="detail-section">
                          <h4>Tables Affected</h4>
                          <div className="file-list">
                            {log.tables_affected.map(t => (
                              <span key={t} className="file-tag clean-tag">{TABLE_LABELS[t] || t}</span>
                            ))}
                          </div>
                        </div>
                      )}

                      {log.details?.per_table?.length > 0 && (
                        <div className="detail-section">
                          <h4>Per-Table Breakdown</h4>
                          <div className="tbl-wrap">
                            <table className="tbl compact">
                              <thead>
                                <tr><th>Table</th><th>Inserted</th><th>Rejected</th><th>Rate</th></tr>
                              </thead>
                              <tbody>
                                {log.details.per_table.map((t, i) => {
                                  const tTotal = (t.inserted || 0) + (t.failed || 0)
                                  const tPct = tTotal > 0 ? ((t.inserted / tTotal) * 100).toFixed(0) : '100'
                                  return (
                                    <tr key={i}>
                                      <td><strong>{t.label || t.table}</strong></td>
                                      <td>{(t.inserted || 0).toLocaleString()}</td>
                                      <td className={t.failed > 0 ? 'warn' : ''}>{t.failed || 0}</td>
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
                        <div className="detail-section">
                          <h4>Verification Results</h4>
                          <div className="tbl-wrap">
                            <table className="tbl compact">
                              <thead><tr><th>Table</th><th>Accuracy</th><th>Wrong Cells</th></tr></thead>
                              <tbody>
                                {log.details.tables.map((t, i) => (
                                  <tr key={i}>
                                    <td><strong>{t.label || t.table}</strong></td>
                                    <td><span className={`accuracy-badge ${t.accuracy >= 99 ? 'high' : t.accuracy >= 90 ? 'med' : 'low'}`}>{t.accuracy}%</span></td>
                                    <td className={t.wrong_cells > 0 ? 'warn' : ''}>{t.wrong_cells}</td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      )}

                      {log.details?.score !== undefined && log.run_type === 'cross_validation' && (
                        <div className="detail-section">
                          <h4>Cross-Validation Summary</h4>
                          <div className="detail-stats">
                            <div><strong>Score:</strong> {log.details.score}%</div>
                            <div><strong>Passed:</strong> {log.details.passed}</div>
                            <div><strong>Failed:</strong> {log.details.failed}</div>
                            <div><strong>Total checks:</strong> {log.details.total_checks}</div>
                          </div>
                        </div>
                      )}

                      {log.details?.accuracy !== undefined && log.run_type === 'roundtrip' && (
                        <div className="detail-section">
                          <h4>Round-Trip Results</h4>
                          <div className="detail-stats">
                            <div><strong>Cell accuracy:</strong> {log.details.accuracy}%</div>
                            <div><strong>Tables passed:</strong> {log.details.tables_passed}/{log.details.tables_total}</div>
                            <div><strong>All passed:</strong> {log.details.all_passed ? 'Yes' : 'No'}</div>
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </>
      )}
    </div>
  )
}


/* ── SVG Ring Chart ── */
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
      <circle
        cx="60" cy="60" r="50" fill="none"
        stroke="#16a34a" strokeWidth="14"
        strokeDasharray={`${cleanLen} ${corruptLen}`}
        strokeDashoffset={circumference * 0.25}
        strokeLinecap="round"
        style={{ transition: 'stroke-dasharray 0.6s ease' }}
      />
      {corrupted > 0 && (
        <circle
          cx="60" cy="60" r="50" fill="none"
          stroke="#dc2626" strokeWidth="14"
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
