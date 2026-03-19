import { useState, useCallback, useMemo, useRef } from 'react'
import { uploadAndNormalize, updateMapping, exportMappedUrl, exportClinicZipUrl, exportMegaUrl, exportSqliteUrl, getAvailableFields, editRow, bulkEdit, reflagTable } from '../api'

const CLINIC_COLORS = ['#4f8cff', '#34d399', '#f59e42', '#ef4444', '#a78bfa', '#f472b6', '#facc15', '#38bdf8']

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

export default function MappingView() {
  const [uploading, setUploading] = useState(false)
  const [session, setSession] = useState(null)
  const [error, setError] = useState('')
  const [activeTable, setActiveTable] = useState(null)
  const [dragOver, setDragOver] = useState(false)
  const fileInput = useRef(null)

  // Mapping state
  const [mappingEdits, setMappingEdits] = useState({}) // srcCol → targetField
  const [targetFields, setTargetFields] = useState({}) // tableName → [fields]
  const [savingMapping, setSavingMapping] = useState(false)

  // Data edit state
  const [editingCell, setEditingCell] = useState(null)
  const [editValue, setEditValue] = useState('')
  const [pendingEdits, setPendingEdits] = useState({})
  const [saving, setSaving] = useState(false)

  // View state
  const [sortField, setSortField] = useState(null)
  const [sortDir, setSortDir] = useState('asc')
  const [page, setPage] = useState(0)
  const [viewTab, setViewTab] = useState('mapping') // mapping | data
  const pageSize = 50

  const handleUpload = async (fileList) => {
    if (!fileList.length) return
    setUploading(true)
    setError('')
    try {
      const res = await uploadAndNormalize(Array.from(fileList))
      setSession(res)
      const tables = Object.keys(res.tables || {})
      if (tables.length) {
        setActiveTable(tables[0])
        // Fetch target fields for all detected tables
        const fieldPromises = tables.map(async t => {
          try {
            const f = await getAvailableFields(t)
            return [t, f.fields]
          } catch { return [t, []] }
        })
        const results = await Promise.all(fieldPromises)
        const fieldsMap = {}
        results.forEach(([t, f]) => { fieldsMap[t] = f })
        setTargetFields(fieldsMap)
      }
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

  const tableData = session?.tables?.[activeTable]
  const currentMapping = tableData?.mapping || {}
  const allRows = tableData?.rows || []

  // Merged mapping: original + edits
  const mergedMapping = useMemo(() => {
    return { ...currentMapping, ...mappingEdits }
  }, [currentMapping, mappingEdits])

  // Source columns from original data
  const sourceColumns = useMemo(() => {
    return Object.keys(currentMapping)
  }, [currentMapping])

  // Available target fields for current table
  const availableTargets = targetFields[activeTable] || []

  // Applied mapping: fields that are mapped
  const mappedFields = useMemo(() => {
    const fields = new Set()
    Object.values(mergedMapping).forEach(v => { if (v) fields.add(v) })
    return fields
  }, [mergedMapping])

  // Display rows with mapped column names
  const displayRows = useMemo(() => {
    let rows = allRows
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
  }, [allRows, sortField, sortDir])

  const totalPages = Math.ceil(displayRows.length / pageSize)
  const pageRows = displayRows.slice(page * pageSize, (page + 1) * pageSize)

  const fields = useMemo(() => {
    if (!allRows.length) return []
    const fieldSet = new Set()
    allRows.forEach(r => Object.keys(r.normalized).forEach(k => fieldSet.add(k)))
    return Array.from(fieldSet).sort()
  }, [allRows])

  // Save mapping to backend
  const applyMapping = async () => {
    if (!session || !activeTable || Object.keys(mappingEdits).length === 0) return
    setSavingMapping(true)
    try {
      const res = await updateMapping({
        sessionId: session.session_id,
        tableName: activeTable,
        mapping: mergedMapping,
      })
      setSession(prev => ({
        ...prev,
        tables: {
          ...prev.tables,
          [activeTable]: {
            ...prev.tables[activeTable],
            rows: res.rows,
            stats: res.table_stats,
            mapping: mergedMapping,
          }
        }
      }))
      setMappingEdits({})
    } catch (e) {
      setError(e.message)
    }
    setSavingMapping(false)
  }

  // Cell edit handlers (same pattern as NormalizeFlag)
  const startEdit = (rowIdx, field, currentValue) => {
    const key = `${rowIdx}-${field}`
    setEditingCell({ rowIdx, field })
    setEditValue(pendingEdits[key] ?? (currentValue ?? ''))
  }

  const cancelEdit = () => { setEditingCell(null); setEditValue('') }

  const saveEdit = () => {
    if (!editingCell) return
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
      await bulkEdit({ sessionId: session.session_id, tableName: activeTable, edits })
      const refreshed = await reflagTable({ sessionId: session.session_id, tableName: activeTable })
      setSession(prev => ({
        ...prev,
        tables: {
          ...prev.tables,
          [activeTable]: {
            ...prev.tables[activeTable],
            rows: refreshed.rows,
            stats: refreshed.table_stats,
          }
        }
      }))
      setPendingEdits({})
    } catch (e) {
      setError(e.message)
    }
    setSaving(false)
  }

  const handleSort = (field) => {
    if (sortField === field) setSortDir(d => d === 'asc' ? 'desc' : 'asc')
    else { setSortField(field); setSortDir('asc') }
    setPage(0)
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') saveEdit()
    if (e.key === 'Escape') cancelEdit()
    if (e.key === 'Tab') { e.preventDefault(); saveEdit() }
  }

  const mappedCount = sourceColumns.filter(c => mergedMapping[c]).length
  const unmappedCount = sourceColumns.length - mappedCount

  return (
    <div className="page">
      <div className="page-top">
        <h1 className="page-title">Column Mapping</h1>
        <p className="page-subtitle">Upload files, review auto-detected mappings, edit data, export normalized CSV</p>
      </div>

      {/* Upload zone */}
      {!session && (
        <div
          className={`dropzone ${dragOver ? 'dropzone-active' : ''}`}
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
            <p className="dropzone-text">Drop CSV, XLSX, or PDF files here</p>
            <p className="dropzone-hint">or click to browse</p>
          </div>
        </div>
      )}

      {uploading && <LoadingState text="Detecting table types, mapping columns, normalizing data..." />}
      {error && <div className="banner err">{error}</div>}

      {session && (
        <>
          {/* File chips */}
          <div className="nf-file-list">
            {session.files?.map((f, i) => (
              <div key={i} className={`nf-file-chip ${f.status}`}>
                <span className="nf-file-name">{f.name}</span>
                {f.clinic && <span className="nf-file-clinic">{f.clinic}</span>}
                {f.status === 'ok' && <span className="nf-file-info">{f.rows} rows → {TABLE_LABELS[f.table] || f.table}</span>}
                {f.status === 'duplicate' && <span className="nf-file-info">Duplicate of {f.duplicate_of}</span>}
                {f.status === 'error' && <span className="nf-file-info">{f.detail}</span>}
              </div>
            ))}
            <button className="btn small outline" onClick={() => { setSession(null); setActiveTable(null); setMappingEdits({}); setPendingEdits({}) }}>
              Upload New
            </button>
          </div>

          {/* Clinic ZIP export */}
          {session.clinics?.length > 0 && (
            <div className="nf-clinic-section">
              <div className="nf-clinic-exports">
                <span className="nf-clinic-exports-label">Export per clinic (ZIP with all clean CSVs):</span>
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
                    {c.name} ({c.files.length} files, {c.total_rows} rows)
                  </a>
                ))}
                <a className="btn small outline nf-mega-export-btn"
                   href={exportMegaUrl(session.session_id)} download>
                  All Tables Merged (CSV)
                </a>
              </div>
              <div className="nf-clinic-exports" style={{ marginTop: 8 }}>
                <span className="nf-clinic-exports-label">SQLite3 export (matches DB schema):</span>
                {session.clinics.map((c, i) => (
                  <a
                    key={c.name}
                    className="btn small outline nf-clinic-export-btn"
                    href={exportSqliteUrl(session.session_id, c.name)}
                    download
                    style={{ '--clinic-color': CLINIC_COLORS[i % CLINIC_COLORS.length] }}
                  >
                    <svg viewBox="0 0 20 20" fill="currentColor" width="14" height="14">
                      <path fillRule="evenodd" d="M10 1c-4.42 0-8 1.34-8 3v12c0 1.66 3.58 3 8 3s8-1.34 8-3V4c0-1.66-3.58-3-8-3zm6 15c0 .34-2.24 1.5-6 1.5S4 16.34 4 16v-2.27C5.58 14.53 7.66 15 10 15s4.42-.47 6-1.27V16zm0-5c0 .34-2.24 1.5-6 1.5S4 11.34 4 11V8.73C5.58 9.53 7.66 10 10 10s4.42-.47 6-1.27V11zm0-5c0 .34-2.24 1.5-6 1.5S4 6.34 4 6V4c0-.34 2.24-1.5 6-1.5s6 1.16 6 1.5v2z" clipRule="evenodd" />
                    </svg>
                    {c.name} (.sqlite3)
                  </a>
                ))}
                <a className="btn small outline nf-mega-export-btn"
                   href={exportSqliteUrl(session.session_id)} download>
                  All Data (.sqlite3)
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
                  onClick={() => { setActiveTable(tname); setPage(0); setMappingEdits({}); setPendingEdits({}); setEditingCell(null); setViewTab('mapping') }}
                >
                  <span>{TABLE_LABELS[tname] || tname}</span>
                  <span className="nf-tab-stats">
                    <span className="nf-tab-clean">{tdata.stats.clean_rows}</span>
                  </span>
                </button>
              ))}
            </div>
          )}

          {activeTable && tableData && (
            <div className="nf-workspace">
              {/* Sub-tabs: Mapping | Data */}
              <div className="mv-sub-tabs">
                <button className={`mv-sub-tab ${viewTab === 'mapping' ? 'active' : ''}`} onClick={() => setViewTab('mapping')}>
                  Column Mapping
                  {unmappedCount > 0 && <span className="mv-badge orange">{unmappedCount}</span>}
                </button>
                <button className={`mv-sub-tab ${viewTab === 'data' ? 'active' : ''}`} onClick={() => setViewTab('data')}>
                  Data Preview &amp; Edit
                </button>
                <div className="mv-sub-spacer" />
                <a className="btn small outline" href={exportMappedUrl(session.session_id, activeTable)} download>
                  Export All
                </a>
                <a className="btn small outline" href={exportMappedUrl(session.session_id, activeTable, true)} download>
                  Export Clean Only
                </a>
              </div>

              {viewTab === 'mapping' && (
                <div className="mv-mapping-panel">
                  <div className="mv-mapping-info">
                    <div className="nf-stat green"><span className="nf-stat-val">{mappedCount}</span><span className="nf-stat-lbl">Mapped</span></div>
                    <div className="nf-stat orange"><span className="nf-stat-val">{unmappedCount}</span><span className="nf-stat-lbl">Unmapped</span></div>
                    <div className="nf-stat"><span className="nf-stat-val">{sourceColumns.length}</span><span className="nf-stat-lbl">Source Cols</span></div>
                    <div className="nf-stat"><span className="nf-stat-val">{availableTargets.length}</span><span className="nf-stat-lbl">Target Fields</span></div>
                    <div className="nf-stat-spacer" />
                    {Object.keys(mappingEdits).length > 0 && (
                      <button className="btn primary small" onClick={applyMapping} disabled={savingMapping}>
                        {savingMapping ? 'Applying...' : `Apply ${Object.keys(mappingEdits).length} mapping changes`}
                      </button>
                    )}
                  </div>

                  <div className="mv-mapping-table-wrap">
                    <table className="mv-mapping-table">
                      <thead>
                        <tr>
                          <th>Source Column</th>
                          <th>Target Field</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {sourceColumns.map(src => {
                          const target = mergedMapping[src] || ''
                          const edited = src in mappingEdits
                          return (
                            <tr key={src} className={!target ? 'mv-row-unmapped' : edited ? 'mv-row-edited' : ''}>
                              <td className="mv-src-col"><code>{src}</code></td>
                              <td className="mv-target-col">
                                <select
                                  className="mv-mapping-select"
                                  value={target}
                                  onChange={e => {
                                    const val = e.target.value
                                    setMappingEdits(prev => ({ ...prev, [src]: val }))
                                  }}
                                >
                                  <option value="">-- unmapped --</option>
                                  {availableTargets.map(f => (
                                    <option key={f} value={f} disabled={mappedFields.has(f) && mergedMapping[src] !== f}>
                                      {f} {mappedFields.has(f) && mergedMapping[src] !== f ? '(used)' : ''}
                                    </option>
                                  ))}
                                </select>
                              </td>
                              <td>
                                {target
                                  ? <span className="pill green">Mapped</span>
                                  : <span className="pill orange">Unmapped</span>
                                }
                                {edited && <span className="pill blue" style={{ marginLeft: 4 }}>Edited</span>}
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {viewTab === 'data' && (
                <>
                  <div className="nf-stats-bar">
                    <div className="nf-stat"><span className="nf-stat-val">{allRows.length}</span><span className="nf-stat-lbl">Rows</span></div>
                    <div className="nf-stat green"><span className="nf-stat-val">{tableData.stats.clean_rows}</span><span className="nf-stat-lbl">Clean</span></div>
                    <div className="nf-stat red"><span className="nf-stat-val">{tableData.stats.error_rows}</span><span className="nf-stat-lbl">Errors</span></div>
                    <div className="nf-stat-spacer" />
                    {Object.keys(pendingEdits).length > 0 && (
                      <button className="btn primary small" onClick={applyAllEdits} disabled={saving}>
                        {saving ? 'Saving...' : `Apply ${Object.keys(pendingEdits).length} edits`}
                      </button>
                    )}
                  </div>

                  <div className="nf-table-wrap">
                    <table className="nf-table">
                      <thead>
                        <tr>
                          <th className="nf-th-idx">#</th>
                          {fields.map(f => (
                            <th key={f} className="nf-th-field" onClick={() => handleSort(f)}>
                              <span className="nf-th-text">{f}</span>
                              {sortField === f && <span className="nf-sort-arrow">{sortDir === 'asc' ? '↑' : '↓'}</span>}
                            </th>
                          ))}
                          <th className="nf-th-flags">Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {pageRows.map(row => {
                          const hasError = row.flags.some(f => f.severity === 'error')
                          const hasWarning = row.flags.some(f => f.severity === 'warning')
                          const rowClass = hasError ? 'nf-row-err' : hasWarning ? 'nf-row-warn' : ''
                          return (
                            <tr key={row.idx} className={rowClass}>
                              <td className="nf-td-idx">{row.idx}</td>
                              {fields.map(f => {
                                const val = row.normalized[f]
                                const pendingKey = `${row.idx}-${f}`
                                const hasPending = pendingKey in pendingEdits
                                const isEditing = editingCell?.rowIdx === row.idx && editingCell?.field === f
                                const cellClass = `nf-td-field ${hasPending ? 'nf-cell-pending' : ''}`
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
                                {row.is_clean
                                  ? <span className="pill green">Clean</span>
                                  : row.flags.map((fl, fi) => (
                                      <span key={fi} className={`nf-flag-chip ${fl.severity}`} title={fl.detail}>
                                        {fl.type.replace(/_/g, ' ')}
                                      </span>
                                    ))
                                }
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>

                  {totalPages > 1 && (
                    <div className="nf-pagination">
                      <button className="btn small outline" disabled={page === 0} onClick={() => setPage(0)}>First</button>
                      <button className="btn small outline" disabled={page === 0} onClick={() => setPage(p => p - 1)}>Prev</button>
                      <span className="nf-page-info">Page {page + 1} of {totalPages} ({displayRows.length} rows)</span>
                      <button className="btn small outline" disabled={page >= totalPages - 1} onClick={() => setPage(p => p + 1)}>Next</button>
                      <button className="btn small outline" disabled={page >= totalPages - 1} onClick={() => setPage(totalPages - 1)}>Last</button>
                    </div>
                  )}
                </>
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
