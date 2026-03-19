import { useState, useEffect, useCallback, useMemo, memo } from 'react'
import { getClinics } from '../api'

const API_URL = 'http://localhost:8000/api'

const TABLE_LABELS = {
  case_data: 'Case Data',
  import_ac_data: 'epaAC',
  import_labs_data: 'Lab Results',
  import_icd10_data: 'ICD-10 / OPS',
  import_device_motion_data: 'Motion (1h)',
  import_device_1hz_motion_data: 'Motion (1Hz)',
  import_medication_inpatient_data: 'Medications',
  import_nursing_daily_reports_data: 'Nursing',
}

const TABLES = Object.keys(TABLE_LABELS)

async function apiGet(path) {
  const res = await fetch(`${API_URL}${path}`)
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

async function apiPatch(path, body) {
  const res = await fetch(`${API_URL}${path}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

async function apiDelete(path) {
  const res = await fetch(`${API_URL}${path}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

const Cell = memo(function Cell({ value, rowId, field, onStartEdit, editingCell, editValue, onEditChange, onEditBlur, onEditKeyDown }) {
  const isEditing = editingCell?.rowId === rowId && editingCell?.field === field
  const display = value === null || value === undefined ? '' : String(value)
  return (
    <td className="dbv-td" onDoubleClick={() => onStartEdit(rowId, field, display)}>
      {isEditing ? (
        <input
          className="nf-cell-input"
          value={editValue}
          onChange={onEditChange}
          onBlur={onEditBlur}
          onKeyDown={onEditKeyDown}
          autoFocus
        />
      ) : (
        <span className="dbv-cell" title={display}>
          {value === null || value === undefined ? <span className="nf-null">null</span> : display}
        </span>
      )}
    </td>
  )
})

// Tables that support clinic filtering via CaseClinicMap (have case_id)
const CLINIC_FILTER_TABLES = new Set([
  'import_labs_data', 'import_icd10_data', 'import_device_motion_data',
  'import_device_1hz_motion_data', 'import_medication_inpatient_data',
  'import_nursing_daily_reports_data', 'import_ac_data',
])

export default function DbViewer() {
  const [activeTable, setActiveTable] = useState(TABLES[0])
  const [tableCounts, setTableCounts] = useState({})
  const [rows, setRows] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // Clinic filter
  const [clinics, setClinics] = useState([])
  const [clinicFilter, setClinicFilter] = useState('')

  // Sort / search / page
  const [sort, setSort] = useState('id')
  const [dir, setDir] = useState('asc')
  const [search, setSearch] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [page, setPage] = useState(0)
  const pageSize = 50

  // Editing
  const [editingCell, setEditingCell] = useState(null)
  const [editValue, setEditValue] = useState('')
  const [saving, setSaving] = useState(false)

  // Load clinics on mount
  useEffect(() => {
    getClinics().then(r => setClinics(r.clinics || [])).catch(() => {})
  }, [])

  // Load row counts for all tables on mount
  useEffect(() => {
    Promise.all(
      TABLES.map(t => apiGet(`/db/${t}/?limit=1&offset=0`).then(r => [t, r.total]).catch(() => [t, 0]))
    ).then(results => {
      const counts = {}
      results.forEach(([t, n]) => { counts[t] = n })
      setTableCounts(counts)
    })
  }, [])

  const loadData = useCallback(async (table, sortField, sortDir, searchVal, pageNum, clinic) => {
    setLoading(true)
    setError('')
    try {
      const offset = pageNum * pageSize
      const params = new URLSearchParams({ sort: sortField, dir: sortDir, limit: pageSize, offset })
      if (searchVal) params.set('search', searchVal)
      if (clinic && CLINIC_FILTER_TABLES.has(table)) params.set('clinic', clinic)
      const res = await apiGet(`/db/${table}/?${params}`)
      setRows(res.rows)
      setTotal(res.total)
    } catch (e) {
      setError(e.message)
    }
    setLoading(false)
  }, [pageSize])

  useEffect(() => {
    loadData(activeTable, sort, dir, search, page, clinicFilter)
  }, [activeTable, sort, dir, search, page, clinicFilter, loadData])

  const handleTableChange = (t) => {
    setActiveTable(t); setPage(0); setSort('id'); setDir('asc')
    setSearch(''); setSearchInput(''); setEditingCell(null)
    if (!CLINIC_FILTER_TABLES.has(t)) setClinicFilter('')
  }

  const handleSort = (field) => {
    if (sort === field) {
      setDir(d => d === 'asc' ? 'desc' : 'asc')
    } else {
      setSort(field); setDir('asc')
    }
    setPage(0)
  }

  const handleSearch = (e) => {
    e.preventDefault()
    setSearch(searchInput)
    setPage(0)
  }

  const startEdit = useCallback((rowId, field, currentValue) => {
    setEditingCell({ rowId, field })
    setEditValue(currentValue)
  }, [])

  const saveEdit = useCallback(async () => {
    if (!editingCell) return
    const { rowId, field } = editingCell
    setEditingCell(null)
    setSaving(true)
    try {
      await apiPatch(`/db/${activeTable}/${rowId}/`, { [field]: editValue })
      setRows(prev => prev.map(r => r.id === rowId ? { ...r, [field]: editValue || null } : r))
    } catch (e) {
      setError(e.message)
    }
    setSaving(false)
  }, [editingCell, editValue, activeTable])

  const cancelEdit = useCallback(() => { setEditingCell(null); setEditValue('') }, [])

  const handleKeyDown = useCallback((e) => {
    if (e.key === 'Enter') saveEdit()
    else if (e.key === 'Escape') cancelEdit()
    else if (e.key === 'Tab') { e.preventDefault(); saveEdit() }
  }, [saveEdit, cancelEdit])

  const handleDelete = async (rowId) => {
    if (!window.confirm('Delete this row?')) return
    try {
      await apiDelete(`/db-delete/${activeTable}/${rowId}/`)
      setRows(prev => prev.filter(r => r.id !== rowId))
      setTotal(t => t - 1)
      setTableCounts(c => ({ ...c, [activeTable]: (c[activeTable] || 1) - 1 }))
    } catch (e) {
      setError(e.message)
    }
  }

  const columns = useMemo(() => {
    if (!rows.length) return []
    return Object.keys(rows[0])
  }, [rows])

  const totalPages = Math.ceil(total / pageSize)

  return (
    <div className="page dbv-page">
      <div className="page-top">
        <h1 className="page-title">Database</h1>
        <p className="page-subtitle">Browse, sort, search and edit all tables — double-click any cell to edit</p>
      </div>

      {/* Table tabs */}
      <div className="dbv-table-tabs">
        {TABLES.map(t => (
          <button
            key={t}
            className={`dbv-tab ${activeTable === t ? 'active' : ''}`}
            onClick={() => handleTableChange(t)}
          >
            {TABLE_LABELS[t]}
            {tableCounts[t] != null && (
              <span className="dbv-tab-count">{tableCounts[t].toLocaleString()}</span>
            )}
          </button>
        ))}
      </div>

      {/* Clinic filter */}
      {CLINIC_FILTER_TABLES.has(activeTable) && clinics.length > 0 && (
        <div className="dbv-clinic-bar">
          <label className="dbv-clinic-label">Clinic</label>
          <select
            className="nf-select"
            value={clinicFilter}
            onChange={e => { setClinicFilter(e.target.value); setPage(0) }}
          >
            <option value="">All clinics</option>
            {clinics.map(c => (
              <option key={c.id} value={c.name}>{c.clinic_key} — {c.name}</option>
            ))}
          </select>
          {clinicFilter && (
            <button className="btn small outline" onClick={() => { setClinicFilter(''); setPage(0) }}>
              Clear
            </button>
          )}
        </div>
      )}

      {/* Toolbar */}
      <div className="dbv-toolbar">
        <form onSubmit={handleSearch} className="dbv-search-form">
          <input
            className="nf-input dbv-search"
            placeholder="Search text fields..."
            value={searchInput}
            onChange={e => setSearchInput(e.target.value)}
          />
          <button className="btn primary small" type="submit">Search</button>
          {search && (
            <button className="btn small outline" type="button" onClick={() => { setSearch(''); setSearchInput(''); setPage(0) }}>
              Clear
            </button>
          )}
        </form>
        <div className="dbv-toolbar-right">
          {saving && <span className="dbv-saving">Saving…</span>}
          <span className="dbv-total">{total.toLocaleString()} rows</span>
        </div>
      </div>

      {error && <div className="banner err">{error}</div>}

      {/* Table */}
      <div className="dbv-wrap">
        {loading ? (
          <div className="loading-state"><div className="loader" /><p>Loading…</p></div>
        ) : rows.length === 0 ? (
          <div className="dbv-empty">No rows found{search ? ` for "${search}"` : ''}</div>
        ) : (
          <table className="dbv-table">
            <thead>
              <tr>
                <th className="dbv-th-action" />
                {columns.map(col => (
                  <th
                    key={col}
                    className={`dbv-th ${sort === col ? 'sorted' : ''}`}
                    onClick={() => handleSort(col)}
                  >
                    {col}
                    {sort === col && <span className="nf-sort-arrow">{dir === 'asc' ? ' ↑' : ' ↓'}</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map(row => (
                <tr key={row.id} className="dbv-row">
                  <td className="dbv-td-action">
                    <button
                      className="dbv-del-btn"
                      title="Delete row"
                      onClick={() => handleDelete(row.id)}
                    >✕</button>
                  </td>
                  {columns.map(col => (
                    <Cell
                      key={col}
                      value={row[col]}
                      rowId={row.id}
                      field={col}
                      onStartEdit={startEdit}
                      editingCell={editingCell}
                      editValue={editValue}
                      onEditChange={e => setEditValue(e.target.value)}
                      onEditBlur={saveEdit}
                      onEditKeyDown={handleKeyDown}
                    />
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="nf-pagination">
          <button className="btn small outline" disabled={page === 0} onClick={() => setPage(0)}>First</button>
          <button className="btn small outline" disabled={page === 0} onClick={() => setPage(p => p - 1)}>Prev</button>
          <span className="nf-page-info">Page {page + 1} of {totalPages} ({total.toLocaleString()} rows)</span>
          <button className="btn small outline" disabled={page >= totalPages - 1} onClick={() => setPage(p => p + 1)}>Next</button>
          <button className="btn small outline" disabled={page >= totalPages - 1} onClick={() => setPage(totalPages - 1)}>Last</button>
        </div>
      )}
    </div>
  )
}
