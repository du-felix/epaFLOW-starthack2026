import { useState, useCallback, useMemo, useRef } from 'react'
import { uploadAndNormalize, editRow, bulkEdit, exportCleanUrl, exportClinicZipUrl, exportMegaUrl, exportSqliteUrl, reflagTable, saveToDb } from '../api'

const TABLE_LABELS = {
  case_data: 'Case Data',
  import_ac_data: 'epaAC Assessments',
  import_labs_data: 'Lab Results',
  import_icd10_data: 'ICD-10 / OPS',
  import_device_motion_data: 'Device Motion (Hourly)',
  import_device_1hz_motion_data: 'Device Motion (1Hz)',
  import_medication_inpatient_data: 'Medications',
  import_nursing_daily_reports_data: 'Nursing Reports',
}

const CLINIC_COLORS = ['#4f8cff', '#34d399', '#f59e42', '#ef4444', '#a78bfa', '#f472b6', '#facc15', '#38bdf8']

const SEVERITY_COLORS = { error: 'red', warning: 'orange', info: 'blue' }

function FlagCell({ flags }) {
  const [open, setOpen] = useState(false)
  const MAX = 2
  if (!flags.length) return null
  const visible = open ? flags : flags.slice(0, MAX)
  const hiddenCount = flags.length - MAX
  return (
    <div className="nf-flag-cell">
      {visible.map((fl, fi) => (
        <span key={fi} className={`nf-flag-chip ${fl.severity}`} title={fl.detail}>
          {fl.type.replace(/_/g, ' ')}
        </span>
      ))}
      {!open && hiddenCount > 0 && (
        <button className="nf-flag-more" onClick={e => { e.stopPropagation(); setOpen(true) }}>
          •••
        </button>
      )}
      {open && flags.length > MAX && (
        <button className="nf-flag-more" onClick={e => { e.stopPropagation(); setOpen(false) }}>
          less
        </button>
      )}
    </div>
  )
}

export default function NormalizeFlag() {
  const [uploading, setUploading] = useState(false)
  const [session, setSession] = useState(null)
  const [error, setError] = useState('')
  const [activeTable, setActiveTable] = useState(null)
  const [viewMode, setViewMode] = useState('all') // all | flagged | clean
  const [sortField, setSortField] = useState(null)
  const [sortDir, setSortDir] = useState('asc')
  const [filterField, setFilterField] = useState('')
  const [filterValue, setFilterValue] = useState('')
  const [filterSeverity, setFilterSeverity] = useState('')
  const [editingCell, setEditingCell] = useState(null) // {rowIdx, field}
  const [editValue, setEditValue] = useState('')
  const [saving, setSaving] = useState(false)
  const [pendingEdits, setPendingEdits] = useState({}) // key: `${rowIdx}-${field}` → value
  const [clinicFilter, setClinicFilter] = useState('') // '' = all, or 'Clinic 1' etc.
  const [dbSaving, setDbSaving] = useState(false)
  const [dbSaveResult, setDbSaveResult] = useState(null)
  const fileInput = useRef(null)
  const [dragOver, setDragOver] = useState(false)

  // Upload handler
  const handleUpload = async (fileList) => {
    if (!fileList.length) return
    setUploading(true)
    setError('')
    try {
      const res = await uploadAndNormalize(Array.from(fileList))
      setSession(res)
      const tables = Object.keys(res.tables || {})
      if (tables.length) setActiveTable(tables[0])
    } catch (e) {
      setError(e.message)
    }
    setUploading(false)
  }

  const onDrop = useCallback((e) => {
    e.preventDefault()
    setDragOver(false)
    handleUpload(e.dataTransfer.files)
  }, [])

  // Current table data
  const tableData = session?.tables?.[activeTable]
  const allRows = tableData?.rows || []
  const stats = tableData?.stats || {}
  const fields = useMemo(() => {
    if (!allRows.length) return []
    const fieldSet = new Set()
    allRows.forEach(r => Object.keys(r.normalized).forEach(k => fieldSet.add(k)))
    return Array.from(fieldSet).sort()
  }, [allRows])

  // Filter + sort rows
  const displayRows = useMemo(() => {
    let rows = allRows
    if (clinicFilter) rows = rows.filter(r => r.clinic === clinicFilter)
    if (viewMode === 'flagged') rows = rows.filter(r => !r.is_clean)
    else if (viewMode === 'clean') rows = rows.filter(r => r.is_clean)

    if (filterSeverity) {
      rows = rows.filter(r => r.flags.some(f => f.severity === filterSeverity))
    }

    if (filterField && filterValue) {
      const fv = filterValue.toLowerCase()
      rows = rows.filter(r => {
        const val = r.normalized[filterField]
        return val !== null && val !== undefined && String(val).toLowerCase().includes(fv)
      })
    }

    if (sortField) {
      rows = [...rows].sort((a, b) => {
        const av = a.normalized[sortField] ?? ''
        const bv = b.normalized[sortField] ?? ''
        const na = Number(av), nb = Number(bv)
        if (!isNaN(na) && !isNaN(nb)) return sortDir === 'asc' ? na - nb : nb - na
        return sortDir === 'asc' ? String(av).localeCompare(String(bv)) : String(bv).localeCompare(String(av))
      })
    }

    return rows
  }, [allRows, viewMode, filterField, filterValue, filterSeverity, sortField, sortDir, clinicFilter])

  // Pagination
  const [page, setPage] = useState(0)
  const pageSize = 50
  const totalPages = Math.ceil(displayRows.length / pageSize)
  const pageRows = displayRows.slice(page * pageSize, (page + 1) * pageSize)

  // Edit handlers
  const startEdit = (rowIdx, field, currentValue) => {
    const key = `${rowIdx}-${field}`
    setEditingCell({ rowIdx, field })
    setEditValue(pendingEdits[key] ?? (currentValue ?? ''))
  }

  const cancelEdit = () => {
    setEditingCell(null)
    setEditValue('')
  }

  const saveEdit = async () => {
    if (!editingCell || !session) return
    const key = `${editingCell.rowIdx}-${editingCell.field}`
    setPendingEdits(prev => ({ ...prev, [key]: editValue }))
    setEditingCell(null)
    setEditValue('')
  }

  const applyAllEdits = async () => {
    if (!session || !activeTable || Object.keys(pendingEdits).length === 0) return
    setSaving(true)
    try {
      const edits = Object.entries(pendingEdits).map(([key, value]) => {
        const [rowIdx, ...fieldParts] = key.split('-')
        return { row_index: parseInt(rowIdx), field: fieldParts.join('-'), value }
      })
      const res = await bulkEdit({ sessionId: session.session_id, tableName: activeTable, edits })
      // Refresh session data
      const refreshed = await reflagTable({ sessionId: session.session_id, tableName: activeTable })
      setSession(prev => ({
        ...prev,
        tables: {
          ...prev.tables,
          [activeTable]: {
            ...prev.tables[activeTable],
            rows: refreshed.rows,
            stats: refreshed.table_stats || res.table_stats,
          }
        }
      }))
      setPendingEdits({})
    } catch (e) {
      setError(e.message)
    }
    setSaving(false)
  }

  const handleSaveToDb = async () => {
    if (!session) return
    setDbSaving(true)
    setDbSaveResult(null)
    setError('')
    try {
      const res = await saveToDb({ sessionId: session.session_id })
      setDbSaveResult(res)
    } catch (e) {
      setError(e.message)
    }
    setDbSaving(false)
  }

  const saveSingleEdit = async (rowIdx, field, value) => {
    setSaving(true)
    try {
      const res = await editRow({ sessionId: session.session_id, tableName: activeTable, rowIndex: rowIdx, field, value })
      // Refresh
      const refreshed = await reflagTable({ sessionId: session.session_id, tableName: activeTable })
      setSession(prev => ({
        ...prev,
        tables: {
          ...prev.tables,
          [activeTable]: {
            ...prev.tables[activeTable],
            rows: refreshed.rows,
            stats: refreshed.table_stats || res.table_stats,
          }
        }
      }))
    } catch (e) {
      setError(e.message)
    }
    setSaving(false)
  }

  const handleSort = (field) => {
    if (sortField === field) {
      setSortDir(d => d === 'asc' ? 'desc' : 'asc')
    } else {
      setSortField(field)
      setSortDir('asc')
    }
    setPage(0)
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') saveEdit()
    if (e.key === 'Escape') cancelEdit()
    if (e.key === 'Tab') {
      e.preventDefault()
      saveEdit()
    }
  }

  return (
    <div className="page">
      <div className="page-top">
        <h1 className="page-title">Normalize &amp; Flag</h1>
        <p className="page-subtitle">Upload files, normalize data, detect and fix quality issues</p>
      </div>

      {/* Upload zone — always visible */}
      <div
        className={`dropzone ${session ? 'dropzone-compact' : ''} ${dragOver ? 'dropzone-active' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        onClick={() => fileInput.current?.click()}
      >
        <input
          ref={fileInput}
          type="file"
          multiple
          accept=".csv,.xlsx,.xls,.pdf"
          style={{ display: 'none' }}
          onChange={(e) => handleUpload(e.target.files)}
        />
        <div className="dropzone-content">
          <svg className="dropzone-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5" />
          </svg>
          {!session
            ? <>
                <p className="dropzone-text">Drop CSV, XLSX, or PDF files here</p>
                <p className="dropzone-hint">or click to browse</p>
              </>
            : <p className="dropzone-text">Drop more files or click to add</p>
          }
        </div>
      </div>

      {uploading && <LoadingState text="Reading files, normalizing data, detecting issues..." />}
      {error && <div className="banner err">{error}</div>}

      {/* Uploaded files list — shown below the dropzone */}
      {session && (
        <>
          <div className="nf-file-list">
            {session.files?.filter(f => !clinicFilter || f.clinic === clinicFilter).map((f, i) => (
              <div key={i} className={`nf-file-chip ${f.status}`}>
                <span className="nf-file-name">{f.name}</span>
                {f.clinic && <span className="nf-file-clinic">{f.clinic}</span>}
                {f.status === 'ok' && <span className="nf-file-info">{f.rows} rows → {TABLE_LABELS[f.table] || f.table}</span>}
                {f.status === 'duplicate' && <span className="nf-file-info">Duplicate of {f.duplicate_of}</span>}
                {f.status === 'error' && <span className="nf-file-info">{f.detail}</span>}
              </div>
            ))}
          </div>

          {/* Action buttons */}
          <div className="nf-actions-bar">
            <button
              className="btn small primary"
              onClick={handleSaveToDb}
              disabled={dbSaving || !!dbSaveResult}
              title="Persist clean rows into the database"
            >
              {dbSaving ? 'Saving...' : dbSaveResult ? 'Saved to DB' : 'Save to Database'}
            </button>
            <a className="btn small primary" href={exportSqliteUrl(session.session_id)} download
               title="Download as SQLite3 file with target epaCC schema">
              Download SQLite
            </a>
            {!session.clinics?.length && (
              <a className="btn small outline" href={exportMegaUrl(session.session_id)} download>
                Export All Merged (CSV)
              </a>
            )}
            <button className="btn small outline" onClick={() => { setSession(null); setActiveTable(null); setPendingEdits({}); setClinicFilter(''); setDbSaveResult(null) }}>
              Reset
            </button>
          </div>

          {/* Save result banner */}
          {dbSaveResult && (
            <div className="banner ok-banner">
              Saved {dbSaveResult.total_clean ?? dbSaveResult.total_inserted} clean rows to database
              {dbSaveResult.total_corrupted > 0 && ` (${dbSaveResult.total_corrupted} corrupted rows skipped)`}
              {' — '}
              {Object.entries(dbSaveResult.tables || {}).map(([t, info]) => (
                <span key={t} className="nf-file-info" style={{ marginRight: 8 }}>
                  {TABLE_LABELS[t] || t}: {info.inserted}
                </span>
              ))}
            </div>
          )}

          {/* Clinic overview */}
          {session.clinics?.length > 0 && (
            <div className="nf-clinic-section">
              <div className="nf-clinic-bar">
                <button
                  className={`nf-clinic-chip ${!clinicFilter ? 'active' : ''}`}
                  onClick={() => setClinicFilter('')}
                >
                  All Clinics
                </button>
                {session.clinics.map((c, i) => (
                  <button
                    key={c.name}
                    className={`nf-clinic-chip ${clinicFilter === c.name ? 'active' : ''}`}
                    style={{ '--clinic-color': CLINIC_COLORS[i % CLINIC_COLORS.length] }}
                    onClick={() => setClinicFilter(clinicFilter === c.name ? '' : c.name)}
                  >
                    <span className="nf-clinic-dot" style={{ background: CLINIC_COLORS[i % CLINIC_COLORS.length] }} />
                    <span className="nf-clinic-name">{c.name}</span>
                    <span className="nf-clinic-meta">{c.files.length} files, {c.total_rows} rows</span>
                  </button>
                ))}
              </div>
              <div className="nf-clinic-exports">
                <span className="nf-clinic-exports-label">Export ZIP:</span>
                {session.clinics.map((c, i) => (
                  <a
                    key={c.name}
                    className="btn small primary nf-clinic-export-btn"
                    href={exportClinicZipUrl(session.session_id, c.name)}
                    download
                    style={{ '--clinic-color': CLINIC_COLORS[i % CLINIC_COLORS.length] }}
                  >
                    <svg viewBox="0 0 20 20" fill="currentColor" width="14" height="14">
                      <path d="M10.75 2.75a.75.75 0 00-1.5 0v8.614L6.295 8.235a.75.75 0 10-1.09 1.03l4.25 4.5a.75.75 0 001.09 0l4.25-4.5a.75.75 0 00-1.09-1.03l-2.955 3.129V2.75z" />
                      <path d="M3.5 12.75a.75.75 0 00-1.5 0v2.5A2.75 2.75 0 004.75 18h10.5A2.75 2.75 0 0018 15.25v-2.5a.75.75 0 00-1.5 0v2.5c0 .69-.56 1.25-1.25 1.25H4.75c-.69 0-1.25-.56-1.25-1.25v-2.5z" />
                    </svg>
                    {c.name}
                  </a>
                ))}
                <a className="btn small outline nf-mega-export-btn"
                   href={exportMegaUrl(session.session_id)} download>
                  All Tables Merged (CSV)
                </a>
                <a className="btn small outline nf-mega-export-btn"
                   href={exportSqliteUrl(session.session_id)} download>
                  SQLite3 Export (DB Schema)
                </a>
              </div>
            </div>
          )}

          {/* Table tabs */}
          {Object.keys(session.tables).length > 0 && (
            <div className="nf-table-tabs">
              {Object.entries(session.tables).map(([tname, tdata]) => (
                <button
                  key={tname}
                  className={`nf-table-tab ${activeTable === tname ? 'active' : ''}`}
                  onClick={() => { setActiveTable(tname); setPage(0); setEditingCell(null); setPendingEdits({}) }}
                >
                  <span>{TABLE_LABELS[tname] || tname}</span>
                  <span className="nf-tab-stats">
                    <span className="nf-tab-clean">{tdata.stats.clean_rows}</span>
                    {tdata.stats.error_rows > 0 && <span className="nf-tab-err">{tdata.stats.error_rows}</span>}
                  </span>
                </button>
              ))}
            </div>
          )}

          {/* Active table view */}
          {activeTable && tableData && (
            <div className="nf-workspace">
              {/* Stats bar */}
              <div className="nf-stats-bar">
                <div className="nf-stat"><span className="nf-stat-val">{stats.total_rows}</span><span className="nf-stat-lbl">Total</span></div>
                <div className="nf-stat green"><span className="nf-stat-val">{stats.clean_rows}</span><span className="nf-stat-lbl">Clean</span></div>
                <div className="nf-stat red"><span className="nf-stat-val">{stats.error_rows}</span><span className="nf-stat-lbl">Errors</span></div>
                <div className="nf-stat orange"><span className="nf-stat-val">{stats.warning_rows}</span><span className="nf-stat-lbl">Warnings</span></div>
                <div className="nf-stat"><span className="nf-stat-val">{stats.clean_pct}%</span><span className="nf-stat-lbl">Clean Rate</span></div>
                <div className="nf-stat-spacer" />
                {Object.keys(pendingEdits).length > 0 && (
                  <button className="btn primary small" onClick={applyAllEdits} disabled={saving}>
                    {saving ? 'Saving...' : `Apply ${Object.keys(pendingEdits).length} edits`}
                  </button>
                )}
                <a className="btn small outline" href={exportCleanUrl(session.session_id, activeTable)} download>
                  Export Clean CSV
                </a>
              </div>

              {/* Toolbar */}
              <div className="nf-toolbar">
                <div className="nf-view-toggle">
                  {['all', 'flagged', 'clean'].map(m => (
                    <button key={m} className={`nf-vt-btn ${viewMode === m ? 'active' : ''}`} onClick={() => { setViewMode(m); setPage(0) }}>
                      {m === 'all' ? `All (${allRows.length})` : m === 'flagged' ? `Flagged (${allRows.filter(r => !r.is_clean).length})` : `Clean (${allRows.filter(r => r.is_clean).length})`}
                    </button>
                  ))}
                </div>
                <div className="nf-filters">
                  <select className="nf-select" value={filterSeverity} onChange={e => { setFilterSeverity(e.target.value); setPage(0) }}>
                    <option value="">All severities</option>
                    <option value="error">Errors only</option>
                    <option value="warning">Warnings only</option>
                    <option value="info">Info only</option>
                  </select>
                  <select className="nf-select" value={filterField} onChange={e => { setFilterField(e.target.value); setPage(0) }}>
                    <option value="">Filter by field...</option>
                    {fields.map(f => <option key={f} value={f}>{f}</option>)}
                  </select>
                  {filterField && (
                    <input className="nf-input" placeholder={`Search ${filterField}...`} value={filterValue} onChange={e => { setFilterValue(e.target.value); setPage(0) }} />
                  )}
                  {(filterField || filterSeverity) && (
                    <button className="btn small outline" onClick={() => { setFilterField(''); setFilterValue(''); setFilterSeverity(''); setPage(0) }}>Clear</button>
                  )}
                </div>
              </div>

              {/* Data table */}
              <div className="nf-table-wrap">
                <table className="nf-table">
                  <thead>
                    <tr>
                      <th className="nf-th-status">Status</th>
                      <th className="nf-th-idx">#</th>
                      {fields.map(f => (
                        <th key={f} className="nf-th-field" onClick={() => handleSort(f)}>
                          <span className="nf-th-text">{f}</span>
                          {sortField === f && <span className="nf-sort-arrow">{sortDir === 'asc' ? '↑' : '↓'}</span>}
                        </th>
                      ))}
                      <th className="nf-th-flags">Flags</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pageRows.map((row) => {
                      const hasError = row.flags.some(f => f.severity === 'error')
                      const hasWarning = row.flags.some(f => f.severity === 'warning')
                      const rowClass = hasError ? 'nf-row-err' : hasWarning ? 'nf-row-warn' : ''
                      return (
                        <tr key={row.idx} className={rowClass}>
                          <td className="nf-td-status">
                            {row.is_clean
                              ? <span className="nf-status-dot green" title="Clean" />
                              : <span className={`nf-status-dot ${hasError ? 'red' : 'orange'}`} title={hasError ? 'Error' : 'Warning'} />
                            }
                            {row.edited && <span className="nf-edited-mark" title="Edited">*</span>}
                          </td>
                          <td className="nf-td-idx">{row.idx}</td>
                          {fields.map(f => {
                            const val = row.normalized[f]
                            const pendingKey = `${row.idx}-${f}`
                            const hasPending = pendingKey in pendingEdits
                            const isEditing = editingCell?.rowIdx === row.idx && editingCell?.field === f
                            const flagsForField = row.flags.filter(fl => fl.detail?.startsWith(f + ':') || fl.detail?.includes(f + '='))
                            const cellClass = `nf-td-field ${flagsForField.length ? 'nf-cell-flagged' : ''} ${hasPending ? 'nf-cell-pending' : ''}`

                            return (
                              <td key={f} className={cellClass} onDoubleClick={() => startEdit(row.idx, f, hasPending ? pendingEdits[pendingKey] : val)}>
                                {isEditing ? (
                                  <input
                                    className="nf-cell-input"
                                    value={editValue}
                                    onChange={e => setEditValue(e.target.value)}
                                    onBlur={saveEdit}
                                    onKeyDown={handleKeyDown}
                                    autoFocus
                                  />
                                ) : (
                                  <span className="nf-cell-val" title={val ?? ''}>
                                    {hasPending ? pendingEdits[pendingKey] : (val ?? <span className="nf-null">null</span>)}
                                  </span>
                                )}
                              </td>
                            )
                          })}
                          <td className="nf-td-flags">
                            <FlagCell flags={row.flags} />
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>

              {/* Pagination */}
              {totalPages > 1 && (
                <div className="nf-pagination">
                  <button className="btn small outline" disabled={page === 0} onClick={() => setPage(0)}>First</button>
                  <button className="btn small outline" disabled={page === 0} onClick={() => setPage(p => p - 1)}>Prev</button>
                  <span className="nf-page-info">
                    Page {page + 1} of {totalPages} ({displayRows.length} rows)
                  </span>
                  <button className="btn small outline" disabled={page >= totalPages - 1} onClick={() => setPage(p => p + 1)}>Next</button>
                  <button className="btn small outline" disabled={page >= totalPages - 1} onClick={() => setPage(totalPages - 1)}>Last</button>
                </div>
              )}

              {/* Flag summary */}
              {stats.flag_types && Object.keys(stats.flag_types).length > 0 && (
                <div className="nf-flag-summary">
                  <h4>Flag Summary</h4>
                  <div className="nf-flag-chips">
                    {Object.entries(stats.flag_types).sort((a, b) => b[1] - a[1]).map(([type, count]) => (
                      <span key={type} className="nf-flag-summary-chip" onClick={() => { setFilterSeverity(''); setFilterField(''); setFilterValue(''); setPage(0) }}>
                        {type.replace(/_/g, ' ')} <b>{count}</b>
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  )
}

function LoadingState({ text }) {
  return (
    <div className="loading-state">
      <div className="loader" />
      <p>{text}</p>
    </div>
  )
}
