import { useState, useEffect } from 'react'
import { getImportLogs } from '../api'

const RUN_TYPE_COLORS = {
  'Error Pipeline': '#2563eb',
  'Verification': '#16a34a',
  'Cross-Validation': '#ca8a04',
  'Round-Trip Test': '#7c3aed',
  'Clinic Harmonization': '#0891b2',
}

const STATUS_LABELS = {
  ok: 'Success',
  warning: 'Warning',
  error: 'Failed',
}

export default function Analytics() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [expanded, setExpanded] = useState(null)

  useEffect(() => {
    loadLogs()
  }, [])

  const loadLogs = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await getImportLogs()
      setData(res)
    } catch (e) {
      setError(e.message)
    }
    setLoading(false)
  }

  const logs = data?.logs || []
  const summary = data?.summary || {}
  const totalInserted = summary.total_inserted || 0
  const totalFailed = summary.total_failed || 0
  const totalProcessed = totalInserted + totalFailed

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Analytics Dashboard</h1>
          <p className="muted">Import history, data quality overview, and pipeline run statistics.</p>
        </div>
        <button className="btn ghost" onClick={loadLogs} disabled={loading}>
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      {error && <div className="banner err-banner">{error}</div>}

      {loading && !data && (
        <div className="pipeline-running">
          <div className="spinner" />
          <p>Loading analytics data...</p>
        </div>
      )}

      {data && (
        <>
          {/* ── Top Metrics ── */}
          <div className="pipeline-summary">
            <div className="summary-card">
              <span className="summary-val">{summary.total_runs || 0}</span>
              <span className="summary-label">Total Runs</span>
            </div>
            <div className="summary-card">
              <span className="summary-val">{totalInserted.toLocaleString()}</span>
              <span className="summary-label">Rows Inserted</span>
            </div>
            <div className={`summary-card ${totalFailed > 0 ? 'warn' : ''}`}>
              <span className="summary-val">{totalFailed.toLocaleString()}</span>
              <span className="summary-label">Rows Rejected</span>
            </div>
            <div className="summary-card">
              <span className="summary-val">
                {totalProcessed > 0 ? ((totalInserted / totalProcessed) * 100).toFixed(1) + '%' : '--'}
              </span>
              <span className="summary-label">Success Rate</span>
            </div>
          </div>

          {/* ── Charts Row ── */}
          <div className="charts-row">
            {/* Success / Rejected ring */}
            <div className="chart-card">
              <h3>Data Quality</h3>
              <div className="ring-container">
                <RingChart
                  inserted={totalInserted}
                  failed={totalFailed}
                />
                <div className="ring-legend">
                  <div className="legend-item">
                    <span className="legend-dot" style={{ background: '#16a34a' }} />
                    <span>Inserted</span>
                    <strong>{totalInserted.toLocaleString()}</strong>
                  </div>
                  <div className="legend-item">
                    <span className="legend-dot" style={{ background: '#dc2626' }} />
                    <span>Rejected</span>
                    <strong>{totalFailed.toLocaleString()}</strong>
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
                        <div
                          className="bar-fill"
                          style={{
                            width: `${(count / maxCount) * 100}%`,
                            background: RUN_TYPE_COLORS[type] || '#6b7280',
                          }}
                        />
                      </div>
                      <span className="bar-count">{count}</span>
                    </div>
                  )
                })}
                {Object.keys(summary.run_type_counts || {}).length === 0 && (
                  <div className="empty">No runs recorded yet</div>
                )}
              </div>
            </div>

            {/* Per-table row counts from recent pipeline runs */}
            <div className="chart-card">
              <h3>Tables Populated</h3>
              <div className="bar-chart">
                {(() => {
                  const tableTotals = {}
                  logs.forEach(l => {
                    if (l.details?.per_table) {
                      l.details.per_table.forEach(t => {
                        const key = t.label || t.table
                        tableTotals[key] = (tableTotals[key] || 0) + (t.inserted || 0)
                      })
                    }
                  })
                  const entries = Object.entries(tableTotals)
                  if (entries.length === 0) return <div className="empty">No table data yet</div>
                  const max = Math.max(...entries.map(([, v]) => v), 1)
                  return entries.map(([name, count]) => (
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

          {/* ── Import Log Table ── */}
          <h2 style={{ margin: '28px 0 12px' }}>Import History</h2>

          {logs.length === 0 && (
            <div className="empty">
              No imports recorded yet. Run the pipeline to see results here.
            </div>
          )}

          <div className="table-results">
            {logs.map(log => {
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
                      <span className={`log-type-dot`} style={{ background: RUN_TYPE_COLORS[log.run_type_label] || '#6b7280' }} />
                      <h3>{log.run_type_label}</h3>
                      <span className="result-total">{dateStr}</span>
                    </div>
                    <div className="result-badges">
                      <span className={`badge ${statusClass}`}>
                        {STATUS_LABELS[log.status] || log.status}
                      </span>
                      {log.rows_inserted > 0 && (
                        <span className="badge ok">{log.rows_inserted.toLocaleString()} inserted</span>
                      )}
                      {log.rows_failed > 0 && (
                        <span className="badge failed">{log.rows_failed.toLocaleString()} rejected</span>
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
                        <div><strong>Rows inserted:</strong> {log.rows_inserted.toLocaleString()}</div>
                        <div><strong>Rows rejected:</strong> {log.rows_failed.toLocaleString()}</div>
                        {total > 0 && <div><strong>Success rate:</strong> {pct}%</div>}
                        {log.files_processed > 0 && <div><strong>Files processed:</strong> {log.files_processed}</div>}
                      </div>

                      {/* Success rate bar */}
                      {total > 0 && (
                        <div className="accuracy-bar-wrap">
                          <div className="accuracy-bar">
                            <div className="accuracy-fill ok" style={{ width: `${pct}%` }} />
                            {log.rows_failed > 0 && (
                              <div className="accuracy-fill bad" style={{ width: `${100 - pct}%` }} />
                            )}
                          </div>
                          <span className="accuracy-text">
                            {log.rows_inserted.toLocaleString()} / {total.toLocaleString()} rows successful
                          </span>
                        </div>
                      )}

                      {/* Tables affected */}
                      {log.tables_affected?.length > 0 && (
                        <div className="detail-section">
                          <h4>Tables Affected</h4>
                          <div className="file-list">
                            {log.tables_affected.map(t => (
                              <span key={t} className="file-tag clean-tag">{t}</span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Per-table breakdown */}
                      {log.details?.per_table?.length > 0 && (
                        <div className="detail-section">
                          <h4>Per-Table Breakdown</h4>
                          <div className="tbl-wrap">
                            <table className="tbl compact">
                              <thead>
                                <tr>
                                  <th>Table</th>
                                  <th>Inserted</th>
                                  <th>Rejected</th>
                                  <th>Rate</th>
                                </tr>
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
                                          <div className="mini-bar" style={{
                                            width: `${tPct}%`,
                                            background: tPct >= 99 ? 'var(--green)' : tPct >= 80 ? 'var(--yellow)' : 'var(--red)',
                                          }} />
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

                      {/* Verification details */}
                      {log.details?.tables?.length > 0 && (
                        <div className="detail-section">
                          <h4>Verification Results</h4>
                          <div className="tbl-wrap">
                            <table className="tbl compact">
                              <thead>
                                <tr><th>Table</th><th>Accuracy</th><th>Wrong Cells</th></tr>
                              </thead>
                              <tbody>
                                {log.details.tables.map((t, i) => (
                                  <tr key={i}>
                                    <td><strong>{t.label || t.table}</strong></td>
                                    <td>
                                      <span className={`accuracy-badge ${t.accuracy >= 99 ? 'high' : t.accuracy >= 90 ? 'med' : 'low'}`}>
                                        {t.accuracy}%
                                      </span>
                                    </td>
                                    <td className={t.wrong_cells > 0 ? 'warn' : ''}>{t.wrong_cells}</td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      )}

                      {/* Cross-validation details */}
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

                      {/* Roundtrip details */}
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
function RingChart({ inserted, failed }) {
  const total = inserted + failed
  if (total === 0) {
    return (
      <svg viewBox="0 0 120 120" className="ring-svg">
        <circle cx="60" cy="60" r="50" fill="none" stroke="#e5e7eb" strokeWidth="14" />
        <text x="60" y="60" textAnchor="middle" dominantBaseline="central" className="ring-pct">--</text>
      </svg>
    )
  }

  const pct = (inserted / total) * 100
  const circumference = 2 * Math.PI * 50
  const successLen = (pct / 100) * circumference
  const failLen = circumference - successLen

  return (
    <svg viewBox="0 0 120 120" className="ring-svg">
      {/* Background */}
      <circle cx="60" cy="60" r="50" fill="none" stroke="#f3f4f6" strokeWidth="14" />
      {/* Success arc */}
      <circle
        cx="60" cy="60" r="50" fill="none"
        stroke="#16a34a" strokeWidth="14"
        strokeDasharray={`${successLen} ${failLen}`}
        strokeDashoffset={circumference * 0.25}
        strokeLinecap="round"
        style={{ transition: 'stroke-dasharray 0.6s ease' }}
      />
      {/* Fail arc */}
      {failed > 0 && (
        <circle
          cx="60" cy="60" r="50" fill="none"
          stroke="#dc2626" strokeWidth="14"
          strokeDasharray={`${failLen} ${successLen}`}
          strokeDashoffset={circumference * 0.25 - successLen}
          strokeLinecap="round"
          style={{ transition: 'stroke-dasharray 0.6s ease' }}
        />
      )}
      {/* Center text */}
      <text x="60" y="55" textAnchor="middle" dominantBaseline="central" className="ring-pct">
        {pct.toFixed(0)}%
      </text>
      <text x="60" y="72" textAnchor="middle" className="ring-sub">success</text>
    </svg>
  )
}
