import { useState, useEffect, useMemo } from 'react'
import { getImportLogs, getDbStats, getClinics } from '../api'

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

const RUN_TYPE_COLORS = {
  'Error Pipeline': '#2563eb',
  'Verification': '#16a34a',
  'Cross-Validation': '#ca8a04',
  'Round-Trip Test': '#7c3aed',
  'Clinic Harmonization': '#0891b2',
  'File Upload': '#e85d04',
}

export default function Analytics() {
  const [data, setData] = useState(null)
  const [dbStats, setDbStats] = useState(null)
  const [clinics, setClinics] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [expanded, setExpanded] = useState(null)
  const [filterRunType, setFilterRunType] = useState('')
  const [filterClinic, setFilterClinic] = useState('')
  const [filterStatus, setFilterStatus] = useState('')

  useEffect(() => { loadAll() }, [])

  const loadAll = async () => {
    setLoading(true)
    setError('')
    try {
      const [logsRes, statsRes, clinicsRes] = await Promise.all([
        getImportLogs(), getDbStats(), getClinics(),
      ])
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
  const cleanPct = totalProcessed > 0 ? ((totalClean / totalProcessed) * 100) : 0

  const totalDbRows = useMemo(() => {
    if (!dbStats) return 0
    return Object.values(dbStats).reduce((s, v) => s + (v.count || 0), 0)
  }, [dbStats])

  const dbTableCounts = useMemo(() => {
    if (!dbStats) return {}
    const counts = {}
    for (const [k, v] of Object.entries(dbStats)) {
      if (v.count > 0) counts[TABLE_LABELS[k] || k] = v.count
    }
    return counts
  }, [dbStats])

  const allRunTypes = useMemo(() => {
    const s = new Set(); logs.forEach(l => s.add(l.run_type_label)); return Array.from(s).sort()
  }, [logs])

  const allClinics = useMemo(() => {
    const s = new Set()
    logs.forEach(l => l.clinic_breakdown && Object.keys(l.clinic_breakdown).forEach(c => s.add(c)))
    return Array.from(s).sort()
  }, [logs])

  const filteredLogs = useMemo(() => {
    let r = logs
    if (filterRunType) r = r.filter(l => l.run_type_label === filterRunType)
    if (filterStatus) r = r.filter(l => l.status === filterStatus)
    if (filterClinic) r = r.filter(l => l.clinic_breakdown && filterClinic in l.clinic_breakdown)
    return r
  }, [logs, filterRunType, filterStatus, filterClinic])

  return (
    <div className="page">
      {/* ── Header ── */}
      <div className="an-page-header">
        <div>
          <h1 className="page-title">Analytics</h1>
          <p className="page-subtitle">Data quality overview, clinic breakdown &amp; import history</p>
        </div>
        <button className="btn small outline" onClick={loadAll} disabled={loading}>
          {loading ? 'Loading…' : '↻ Refresh'}
        </button>
      </div>

      {error && <div className="banner err">{error}</div>}

      {loading && !data && (
        <div className="loading-state"><div className="loader" /><p>Loading analytics…</p></div>
      )}

      {data && (
        <>
          {/* ── KPI Strip ── */}
          <div className="an-kpi-row">
            <KpiCard label="Total Runs" value={summary.total_runs || 0} icon="▶" />
            <KpiCard label="Clean Rows" value={totalClean.toLocaleString()} icon="✓" accent="green" />
            <KpiCard label="Corrupted" value={totalCorrupted.toLocaleString()} icon="✕" accent="red" />
            <KpiCard
              label="Clean Rate"
              value={totalProcessed > 0 ? cleanPct.toFixed(1) + '%' : '—'}
              icon="◎"
              accent={cleanPct >= 90 ? 'green' : cleanPct >= 70 ? 'yellow' : 'red'}
            />
            <KpiCard label="DB Records" value={totalDbRows.toLocaleString()} icon="⊞" />
          </div>

          {/* ── Charts ── */}
          <div className="an-charts-grid">
            {/* Quality ring */}
            <div className="chart-card an-quality-card">
              <div className="an-card-header"><h3>Data Quality</h3></div>
              <div className="an-ring-wrap">
                <RingChart clean={totalClean} corrupted={totalCorrupted} />
              </div>
              <div className="an-ring-legend">
                <div className="an-legend-row">
                  <span className="an-legend-dot" style={{ background: '#16a34a' }} />
                  <span>Clean</span>
                  <strong>{totalClean.toLocaleString()}</strong>
                </div>
                <div className="an-legend-row">
                  <span className="an-legend-dot" style={{ background: '#dc2626' }} />
                  <span>Corrupted</span>
                  <strong>{totalCorrupted.toLocaleString()}</strong>
                </div>
              </div>
            </div>

            {/* DB Tables bar */}
            <div className="chart-card">
              <div className="an-card-header"><h3>Database Tables</h3></div>
              <BarChart
                entries={Object.entries(dbTableCounts).sort((a, b) => b[1] - a[1])}
                color="#2563eb"
                empty="No data saved to database yet"
              />
            </div>

            {/* Runs by type */}
            <div className="chart-card">
              <div className="an-card-header"><h3>Runs by Type</h3></div>
              <BarChart
                entries={Object.entries(summary.run_type_counts || {})}
                colorFn={([type]) => RUN_TYPE_COLORS[type] || '#6b7280'}
                empty="No runs recorded yet"
              />
            </div>
          </div>

          {/* ── Clinic Breakdown ── */}
          {clinics.length > 0 && (
            <div className="chart-card an-clinic-card">
              <div className="an-card-header">
                <h3>Clinic Breakdown</h3>
                <span className="an-card-badge">{clinics.length} clinics</span>
              </div>
              <div className="an-clinic-grid">
                {clinics.map(c => {
                  const tot = c.total_rows || 0
                  const pct = tot > 0 ? (c.clean_rows / tot) * 100 : 0
                  const color = pct >= 90 ? '#16a34a' : pct >= 70 ? '#ca8a04' : '#dc2626'
                  return (
                    <div key={c.id} className="an-clinic-row">
                      <div className="an-clinic-identity">
                        <code className="an-clinic-key">{c.clinic_key || '—'}</code>
                        <span className="an-clinic-name">{c.name}</span>
                      </div>
                      <div className="an-clinic-stats">
                        <span className="an-clinic-num green">{(c.clean_rows || 0).toLocaleString()}</span>
                        <span className="an-clinic-sep">/</span>
                        <span className="an-clinic-num">{tot.toLocaleString()}</span>
                        <span className="an-clinic-lbl">rows</span>
                      </div>
                      <div className="an-clinic-bar-wrap">
                        <div className="an-clinic-bar-track">
                          <div className="an-clinic-bar-fill" style={{ width: `${pct}%`, background: color }} />
                        </div>
                        <span className="an-clinic-pct" style={{ color }}>{pct.toFixed(0)}%</span>
                      </div>
                      <div className="an-clinic-meta">
                        <span>{c.files_imported || 0} files</span>
                        {c.last_seen && <span>{new Date(c.last_seen).toLocaleDateString()}</span>}
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )}

          {/* ── Import History ── */}
          <div className="an-history-section">
            <div className="an-history-header">
              <h2>Import History</h2>
              <div className="an-history-filters">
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

            {filteredLogs.length === 0 ? (
              <div className="an-empty">
                {logs.length === 0
                  ? 'No imports recorded yet. Upload files and save to the database to see results here.'
                  : 'No logs match the current filters.'}
              </div>
            ) : (
              <div className="an-log-list">
                {filteredLogs.map(log => (
                  <LogCard
                    key={log.id}
                    log={log}
                    isOpen={expanded === log.id}
                    onToggle={() => setExpanded(expanded === log.id ? null : log.id)}
                  />
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}

/* ── KPI Card ── */
function KpiCard({ label, value, icon, accent }) {
  return (
    <div className={`an-kpi-card${accent ? ` an-kpi-${accent}` : ''}`}>
      <div className="an-kpi-icon">{icon}</div>
      <div className="an-kpi-body">
        <div className="an-kpi-value">{value}</div>
        <div className="an-kpi-label">{label}</div>
      </div>
    </div>
  )
}

/* ── Bar Chart ── */
function BarChart({ entries, color, colorFn, empty }) {
  if (!entries.length) return <div className="an-empty-sm">{empty}</div>
  const max = Math.max(...entries.map(([, v]) => v), 1)
  return (
    <div className="an-bar-chart">
      {entries.map(([name, count]) => {
        const c = colorFn ? colorFn([name, count]) : color
        return (
          <div key={name} className="an-bar-row">
            <span className="an-bar-label" title={name}>{name}</span>
            <div className="an-bar-track">
              <div className="an-bar-fill" style={{ width: `${(count / max) * 100}%`, background: c }} />
            </div>
            <span className="an-bar-count">{typeof count === 'number' ? count.toLocaleString() : count}</span>
          </div>
        )
      })}
    </div>
  )
}

/* ── Log Card ── */
function LogCard({ log, isOpen, onToggle }) {
  const total = (log.rows_inserted || 0) + (log.rows_failed || 0)
  const pct = total > 0 ? ((log.rows_inserted / total) * 100) : 100
  const dateStr = new Date(log.started_at).toLocaleString()
  const duration = log.duration_ms > 1000
    ? `${(log.duration_ms / 1000).toFixed(1)}s`
    : `${log.duration_ms}ms`
  const statusColor = log.status === 'ok' ? '#16a34a' : log.status === 'warning' ? '#ca8a04' : '#dc2626'
  const dotColor = RUN_TYPE_COLORS[log.run_type_label] || '#6b7280'

  return (
    <div className={`an-log-card${isOpen ? ' open' : ''}`} style={{ '--status-color': statusColor }}>
      <div className="an-log-header" onClick={onToggle}>
        <span className="an-log-dot" style={{ background: dotColor }} />
        <div className="an-log-title">
          <span className="an-log-type">{log.run_type_label}</span>
          <span className="an-log-date">{dateStr}</span>
        </div>
        <div className="an-log-badges">
          {log.rows_inserted > 0 && (
            <span className="an-badge green">{log.rows_inserted.toLocaleString()} clean</span>
          )}
          {log.rows_failed > 0 && (
            <span className="an-badge red">{log.rows_failed.toLocaleString()} corrupt</span>
          )}
          <span className="an-badge gray">{duration}</span>
          <span className={`an-status-pill ${log.status}`}>
            {log.status === 'ok' ? 'Success' : log.status === 'warning' ? 'Warning' : 'Failed'}
          </span>
        </div>
        <span className="an-log-chevron">{isOpen ? '▲' : '▼'}</span>
      </div>

      {isOpen && (
        <div className="an-log-body">
          {/* Progress bar */}
          {total > 0 && (
            <div className="an-progress-wrap">
              <div className="an-progress-track">
                <div className="an-progress-fill" style={{ width: `${pct}%` }} />
              </div>
              <span className="an-progress-label">
                {log.rows_inserted.toLocaleString()} / {total.toLocaleString()} rows clean ({pct.toFixed(1)}%)
              </span>
            </div>
          )}

          <div className="an-detail-grid">
            <div className="an-detail-item"><span>Run type</span><strong>{log.run_type_label}</strong></div>
            <div className="an-detail-item"><span>Started</span><strong>{dateStr}</strong></div>
            <div className="an-detail-item"><span>Duration</span><strong>{duration}</strong></div>
            <div className="an-detail-item"><span>Status</span><strong style={{ color: statusColor }}>{log.status}</strong></div>
            {log.files_processed > 0 && (
              <div className="an-detail-item"><span>Files</span><strong>{log.files_processed}</strong></div>
            )}
          </div>

          {log.clinic_breakdown && Object.keys(log.clinic_breakdown).length > 0 && (
            <div className="an-detail-section">
              <h4>Clinic Breakdown</h4>
              <div className="an-tag-list">
                {Object.entries(log.clinic_breakdown).map(([clinic, info]) => (
                  <span key={clinic} className="an-tag green">
                    {clinic}: {info.inserted} rows
                  </span>
                ))}
              </div>
            </div>
          )}

          {log.tables_affected?.length > 0 && (
            <div className="an-detail-section">
              <h4>Tables Affected</h4>
              <div className="an-tag-list">
                {log.tables_affected.map(t => (
                  <span key={t} className="an-tag blue">{TABLE_LABELS[t] || t}</span>
                ))}
              </div>
            </div>
          )}

          {log.details?.per_table?.length > 0 && (
            <div className="an-detail-section">
              <h4>Per-Table Breakdown</h4>
              <table className="an-mini-table">
                <thead><tr><th>Table</th><th>Inserted</th><th>Rejected</th><th>Rate</th></tr></thead>
                <tbody>
                  {log.details.per_table.map((t, i) => {
                    const tt = (t.inserted || 0) + (t.failed || 0)
                    const tp = tt > 0 ? ((t.inserted / tt) * 100).toFixed(0) : '100'
                    return (
                      <tr key={i}>
                        <td><strong>{t.label || t.table}</strong></td>
                        <td>{(t.inserted || 0).toLocaleString()}</td>
                        <td className={t.failed > 0 ? 'warn' : ''}>{t.failed || 0}</td>
                        <td>
                          <div className="mini-bar-wrap">
                            <div className="mini-bar-track">
                              <div className="mini-bar" style={{ width: `${tp}%`, background: tp >= 99 ? 'var(--green)' : tp >= 80 ? 'var(--yellow)' : 'var(--red)' }} />
                            </div>
                            <span>{tp}%</span>
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

/* ── SVG Ring Chart ── */
function RingChart({ clean, corrupted }) {
  const total = clean + corrupted
  const r = 52
  const circ = 2 * Math.PI * r
  if (total === 0) {
    return (
      <svg viewBox="0 0 120 120" className="an-ring-svg">
        <circle cx="60" cy="60" r={r} fill="none" stroke="var(--border)" strokeWidth="12" />
        <text x="60" y="60" textAnchor="middle" dominantBaseline="central" className="an-ring-pct">—</text>
      </svg>
    )
  }
  const pct = (clean / total) * 100
  const cleanLen = (pct / 100) * circ
  return (
    <svg viewBox="0 0 120 120" className="an-ring-svg">
      <circle cx="60" cy="60" r={r} fill="none" stroke="var(--border-light)" strokeWidth="12" />
      <circle
        cx="60" cy="60" r={r} fill="none"
        stroke="#dc2626" strokeWidth="12"
        strokeDasharray={`${circ} 0`}
        strokeDashoffset={circ * 0.25}
      />
      <circle
        cx="60" cy="60" r={r} fill="none"
        stroke="#16a34a" strokeWidth="12"
        strokeDasharray={`${cleanLen} ${circ - cleanLen}`}
        strokeDashoffset={circ * 0.25}
        strokeLinecap="butt"
        style={{ transition: 'stroke-dasharray 0.6s ease' }}
      />
      <text x="60" y="55" textAnchor="middle" dominantBaseline="central" className="an-ring-pct">
        {pct.toFixed(0)}%
      </text>
      <text x="60" y="74" textAnchor="middle" dominantBaseline="central" className="an-ring-sub">
        clean
      </text>
    </svg>
  )
}
