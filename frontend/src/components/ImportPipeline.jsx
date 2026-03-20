import { useState, useCallback, useMemo, useRef, memo, useEffect } from "react";
import {
  uploadAndNormalize,
  bulkEdit,
  reflagTable,
  updateMapping,
  getAvailableFields,
  exportMappedUrl,
  saveToDb,
  exportSqliteUrl,
  exportMegaUrl,
  getImportLogs,
} from "../api";

const STEPS = ["Upload", "Review & Fix", "Column Mapping", "Export"];

const TABLE_LABELS = {
  import_labs_data: "Lab Results",
  import_icd10_data: "ICD-10 / OPS",
  import_device_motion_data: "Device Motion (Hourly)",
  import_device_1hz_motion_data: "Device Motion (1Hz)",
  import_medication_inpatient_data: "Medications",
  import_nursing_daily_reports_data: "Nursing Reports",
  import_ac_data: "epaAC Assessments",
};

function UnmappedList({ columns }) {
  const [open, setOpen] = useState(false);
  const PREVIEW = 6;
  const shown = open ? columns : columns.slice(0, PREVIEW);
  const hidden = columns.length - PREVIEW;
  return (
    <div className="nf-file-unmapped">
      <button
        className="nf-file-unmapped-toggle"
        onClick={() => setOpen((o) => !o)}
      >
        <span>{open ? "▲" : "▼"}</span>
        <span>{columns.length} unmapped columns</span>
      </button>
      {open && (
        <div className="nf-file-unmapped-body">
          {shown.map((c, i) => (
            <code key={i}>{c}</code>
          ))}
        </div>
      )}
    </div>
  );
}

function FlagCell({ flags }) {
  const [open, setOpen] = useState(false);
  const MAX = 2;
  if (!flags.length) return null;
  const visible = open ? flags : flags.slice(0, MAX);
  const hiddenCount = flags.length - MAX;
  return (
    <div className="nf-flag-cell">
      {visible.map((fl, fi) => (
        <span
          key={fi}
          className={`nf-flag-chip ${fl.severity}`}
          title={fl.detail}
        >
          {fl.type.replace(/_/g, " ")}
        </span>
      ))}
      {!open && hiddenCount > 0 && (
        <button
          className="nf-flag-more"
          onClick={(e) => {
            e.stopPropagation();
            setOpen(true);
          }}
        >
          •••
        </button>
      )}
      {open && flags.length > MAX && (
        <button
          className="nf-flag-more"
          onClick={(e) => {
            e.stopPropagation();
            setOpen(false);
          }}
        >
          less
        </button>
      )}
    </div>
  );
}

// Memoized row to prevent full-table re-renders when only one cell is edited
const DataRow = memo(function DataRow({
  row,
  fields,
  editingCell,
  editValue,
  pendingEdits,
  onDoubleClick,
  onEditChange,
  onEditBlur,
  onEditKeyDown,
}) {
  const hasError = row.flags.some((f) => f.severity === "error");
  const hasWarning = row.flags.some((f) => f.severity === "warning");
  return (
    <tr className={hasError ? "nf-row-err" : hasWarning ? "nf-row-warn" : ""}>
      <td className="nf-td-status">
        {row.is_clean ? (
          <span className="nf-status-dot green" />
        ) : (
          <span className={`nf-status-dot ${hasError ? "red" : "orange"}`} />
        )}
        {row.edited && (
          <span className="nf-edited-mark" title="Edited">
            *
          </span>
        )}
      </td>
      <td className="nf-td-idx">{row.idx}</td>
      {fields.map((f) => {
        const val = row.normalized[f];
        const pendingKey = `${row.idx}-${f}`;
        const hasPending = pendingKey in pendingEdits;
        const isEditing =
          editingCell?.rowIdx === row.idx && editingCell?.field === f;
        const flagged = row.flags.some((fl) => fl.detail?.includes(f));
        return (
          <td
            key={f}
            className={`nf-td-field${flagged ? " nf-cell-flagged" : ""}${hasPending ? " nf-cell-pending" : ""}`}
            onDoubleClick={() =>
              onDoubleClick(
                row.idx,
                f,
                hasPending ? pendingEdits[pendingKey] : val,
              )
            }
          >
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
              <span className="nf-cell-val">
                {hasPending
                  ? pendingEdits[pendingKey]
                  : (val ?? <span className="nf-null">null</span>)}
              </span>
            )}
          </td>
        );
      })}
      <td className="nf-td-flags">
        <FlagCell flags={row.flags} />
      </td>
    </tr>
  );
});

export default function ImportPipeline({ onRunningChange }) {
  const [step, setStep] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [session, setSession] = useState(null);
  const [error, setError] = useState("");
  const [dragOver, setDragOver] = useState(false);
  const fileInput = useRef(null);
  const [importHistory, setImportHistory] = useState([]);
  const uploadAbortRef = useRef(null);
  const dbAbortRef = useRef(null);

  useEffect(() => {
    getImportLogs()
      .then((r) => {
        const uploads = (r.logs || []).filter((l) => l.run_type === "upload");
        setImportHistory(uploads);
      })
      .catch(() => {});
  }, [session]); // refresh when a new session is saved

  // Review step
  const [activeTable, setActiveTable] = useState(null);
  const [viewMode, setViewMode] = useState("all");
  const [sortField, setSortField] = useState(null);
  const [sortDir, setSortDir] = useState("asc");
  const [filterSeverity, setFilterSeverity] = useState("");
  const [editingCell, setEditingCell] = useState(null);
  const [editValue, setEditValue] = useState("");
  const [pendingEdits, setPendingEdits] = useState({});
  const [saving, setSaving] = useState(false);
  const [page, setPage] = useState(0);
  const pageSize = 50;

  // Pipeline mode — which rows flow to mapping & export
  const [pipelineMode, setPipelineMode] = useState("clean"); // 'clean' | 'all'

  // Mapping step
  const [mappingViewTab, setMappingViewTab] = useState("mapping"); // 'mapping' | 'data'
  const [mappingEdits, setMappingEdits] = useState({});
  const [targetFields, setTargetFields] = useState({});
  const [savingMapping, setSavingMapping] = useState(false);

  // Export step
  const [dbSaving, setDbSaving] = useState(false);
  const [dbSaveResult, setDbSaveResult] = useState(null);

  const handleUpload = async (fileList) => {
    if (!fileList.length) return;
    const controller = new AbortController();
    uploadAbortRef.current = controller;
    setUploading(true);
    setError("");
    onRunningChange?.(true);
    try {
      const res = await uploadAndNormalize(Array.from(fileList), controller.signal);
      setSession(res);
      const tables = Object.keys(res.tables || {});
      if (tables.length) {
        setActiveTable(tables[0]);
        const results = await Promise.all(
          tables.map(async (t) => {
            try {
              const f = await getAvailableFields(t);
              return [t, f.fields];
            } catch {
              return [t, []];
            }
          }),
        );
        const fieldsMap = {};
        results.forEach(([t, f]) => {
          fieldsMap[t] = f;
        });
        setTargetFields(fieldsMap);
      }
      setStep(1);
    } catch (e) {
      if (e.name !== "AbortError") setError(e.message);
    }
    uploadAbortRef.current = null;
    setUploading(false);
    onRunningChange?.(false);
  };

  const cancelUpload = () => {
    uploadAbortRef.current?.abort();
  };

  const onDrop = useCallback((e) => {
    e.preventDefault();
    setDragOver(false);
    handleUpload(e.dataTransfer.files);
  }, []);

  const tableData = session?.tables?.[activeTable];
  const stats = tableData?.stats || {};

  // Pre-filter rows based on pipelineMode choice made at end of step 1
  const allRows = useMemo(() => {
    const rows = tableData?.rows || [];
    return pipelineMode === "clean" ? rows.filter((r) => r.is_clean) : rows;
  }, [tableData, pipelineMode]);

  const fields = useMemo(() => {
    if (!allRows.length) return [];
    const s = new Set();
    allRows.forEach((r) => Object.keys(r.normalized).forEach((k) => s.add(k)));
    return Array.from(s).sort();
  }, [allRows]);

  const displayRows = useMemo(() => {
    let rows = allRows;
    if (viewMode === "flagged") rows = rows.filter((r) => !r.is_clean);
    else if (viewMode === "clean") rows = rows.filter((r) => r.is_clean);
    if (filterSeverity)
      rows = rows.filter((r) =>
        r.flags.some((f) => f.severity === filterSeverity),
      );
    if (sortField) {
      rows = [...rows].sort((a, b) => {
        const av = a.normalized[sortField] ?? "",
          bv = b.normalized[sortField] ?? "";
        const na = Number(av),
          nb = Number(bv);
        if (!isNaN(na) && !isNaN(nb))
          return sortDir === "asc" ? na - nb : nb - na;
        return sortDir === "asc"
          ? String(av).localeCompare(String(bv))
          : String(bv).localeCompare(String(av));
      });
    }
    return rows;
  }, [allRows, viewMode, filterSeverity, sortField, sortDir]);

  const totalPages = Math.ceil(displayRows.length / pageSize);
  const pageRows = displayRows.slice(page * pageSize, (page + 1) * pageSize);

  const startEdit = useCallback(
    (rowIdx, field, currentValue) => {
      setEditingCell({ rowIdx, field });
      setEditValue(pendingEdits[`${rowIdx}-${field}`] ?? currentValue ?? "");
    },
    [pendingEdits],
  );

  const saveEdit = useCallback(() => {
    if (!editingCell) return;
    setPendingEdits((prev) => ({
      ...prev,
      [`${editingCell.rowIdx}-${editingCell.field}`]: editValue,
    }));
    setEditingCell(null);
    setEditValue("");
  }, [editingCell, editValue]);

  const cancelEdit = useCallback(() => {
    setEditingCell(null);
    setEditValue("");
  }, []);

  const handleKeyDown = useCallback(
    (e) => {
      if (e.key === "Enter") saveEdit();
      else if (e.key === "Escape") cancelEdit();
      else if (e.key === "Tab") {
        e.preventDefault();
        saveEdit();
      }
    },
    [saveEdit, cancelEdit],
  );

  const applyAllEdits = async () => {
    if (!session || !activeTable || !Object.keys(pendingEdits).length) return;
    setSaving(true);
    try {
      const edits = Object.entries(pendingEdits).map(([key, value]) => {
        const [rowIdx, ...fp] = key.split("-");
        return { row_index: parseInt(rowIdx), field: fp.join("-"), value };
      });
      await bulkEdit({
        sessionId: session.session_id,
        tableName: activeTable,
        edits,
      });
      const refreshed = await reflagTable({
        sessionId: session.session_id,
        tableName: activeTable,
      });
      setSession((prev) => ({
        ...prev,
        tables: {
          ...prev.tables,
          [activeTable]: {
            ...prev.tables[activeTable],
            rows: refreshed.rows,
            stats: refreshed.table_stats,
          },
        },
      }));
      setPendingEdits({});
    } catch (e) {
      setError(e.message);
    }
    setSaving(false);
  };

  // Mapping
  const currentMapping = tableData?.mapping || {};
  const mergedMapping = useMemo(
    () => ({ ...currentMapping, ...mappingEdits }),
    [currentMapping, mappingEdits],
  );
  const sourceColumns = useMemo(
    () => Object.keys(currentMapping),
    [currentMapping],
  );
  const availableTargets = targetFields[activeTable] || [];
  const mappedFields = useMemo(() => {
    const s = new Set();
    Object.values(mergedMapping).forEach((v) => {
      if (v) s.add(v);
    });
    return s;
  }, [mergedMapping]);
  const mappedCount = sourceColumns.filter((c) => mergedMapping[c]).length;
  const unmappedCount = sourceColumns.length - mappedCount;

  const applyMapping = async () => {
    if (!session || !activeTable || !Object.keys(mappingEdits).length) return;
    setSavingMapping(true);
    try {
      const res = await updateMapping({
        sessionId: session.session_id,
        tableName: activeTable,
        mapping: mergedMapping,
      });
      setSession((prev) => ({
        ...prev,
        tables: {
          ...prev.tables,
          [activeTable]: {
            ...prev.tables[activeTable],
            rows: res.rows,
            stats: res.table_stats,
            mapping: mergedMapping,
          },
        },
      }));
      setMappingEdits({});
    } catch (e) {
      setError(e.message);
    }
    setSavingMapping(false);
  };

  // Export
  const handleSaveToDb = async () => {
    if (!session) return;
    const controller = new AbortController();
    dbAbortRef.current = controller;
    setDbSaving(true);
    setDbSaveResult(null);
    onRunningChange?.(true);
    try {
      const res = await saveToDb({
        sessionId: session.session_id,
        cleanOnly: pipelineMode === "clean",
        signal: controller.signal,
      });
      setDbSaveResult(res);
    } catch (e) {
      if (e.name !== "AbortError") setError(e.message);
    }
    dbAbortRef.current = null;
    setDbSaving(false);
    onRunningChange?.(false);
  };

  const cancelDbSave = () => {
    dbAbortRef.current?.abort();
  };

  const reset = () => {
    setStep(0);
    setSession(null);
    setActiveTable(null);
    setPendingEdits({});
    setMappingEdits({});
    setDbSaveResult(null);
    setError("");
    setSortField(null);
    setViewMode("all");
    setFilterSeverity("");
    setPage(0);
    setMappingViewTab("mapping");
    setPipelineMode("clean");
  };

  const totalClean = useMemo(
    () =>
      session
        ? Object.values(session.tables).reduce(
            (s, t) => s + (t.stats.clean_rows || 0),
            0,
          )
        : 0,
    [session],
  );
  const totalCorrupted = useMemo(
    () =>
      session
        ? Object.values(session.tables).reduce(
            (s, t) => s + (t.stats.error_rows || 0),
            0,
          )
        : 0,
    [session],
  );

  // Rows actually flowing through the pipeline based on pipelineMode
  const pipelineRowCount =
    pipelineMode === "clean" ? totalClean : totalClean + totalCorrupted;

  return (
    <div className="page">
      <div className="page-top">
        <h1 className="page-title">Import Pipeline</h1>
        <p className="page-subtitle">
          Upload → Normalize &amp; Flag → Column Mapping → Export
        </p>
      </div>

      {/* Stepper */}
      <div className="ip-stepper">
        {STEPS.map((s, i) => (
          <div
            key={s}
            className={`ip-step${step === i ? " active" : ""}${step > i ? " done" : ""}`}
          >
            <div className="ip-step-num">{step > i ? "✓" : i + 1}</div>
            <span className="ip-step-label">{s}</span>
            {i < STEPS.length - 1 && <div className="ip-step-line" />}
          </div>
        ))}
      </div>

      {error && <div className="banner err">{error}</div>}

      {/* Step 0: Upload */}
      {step === 0 && (
        <>
          {uploading ? (
            <div className="loading-state">
              <div className="loader" />
              <p>
                Reading files, normalizing data, detecting column mappings...
              </p>
              <button className="btn outline small ip-cancel-btn" onClick={cancelUpload}>
                Cancel
              </button>
            </div>
          ) : (
            <div
              className={`dropzone ip-dropzone${dragOver ? " dropzone-active" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={onDrop}
              onClick={() => fileInput.current?.click()}
            >
              <input
                ref={fileInput}
                type="file"
                multiple
                accept=".csv,.xlsx,.xls,.pdf,.zip,.tar,.tgz,.gz"
                style={{ display: "none" }}
                onChange={(e) => handleUpload(e.target.files)}
              />
              <div className="dropzone-content">
                <svg
                  className="dropzone-icon"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.5"
                >
                  <path d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5" />
                </svg>
                <p className="dropzone-text">
                  Drop CSV, XLSX, PDF, or ZIP/TAR archives here
                </p>
                <p className="dropzone-hint">
                  Archives are auto-extracted — data will be normalized,
                  flagged, and column-mapped
                </p>
              </div>
            </div>
          )}

          {/* Import history */}
          {!uploading && importHistory.length > 0 && (
            <div className="ip-history">
              <h2 className="ip-history-title">Previous Imports</h2>
              <div className="ip-history-list">
                {importHistory.map((log) => {
                  const total =
                    (log.rows_inserted || 0) + (log.rows_failed || 0);
                  const pct =
                    total > 0
                      ? Math.round((log.rows_inserted / total) * 100)
                      : 100;
                  const date = new Date(log.started_at);
                  const clinics = log.clinic_breakdown
                    ? Object.keys(log.clinic_breakdown)
                    : [];
                  const tables = log.tables_affected || [];
                  return (
                    <div key={log.id} className="ip-history-row">
                      <div className="ip-history-date">
                        <span className="ip-history-day">
                          {date.toLocaleDateString()}
                        </span>
                        <span className="ip-history-time">
                          {date.toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                      </div>
                      <div className="ip-history-stats">
                        <span className="ip-history-clean">
                          {(log.rows_inserted || 0).toLocaleString()} clean
                        </span>
                        {log.rows_failed > 0 && (
                          <span className="ip-history-corrupt">
                            {log.rows_failed.toLocaleString()} corrupt
                          </span>
                        )}
                      </div>
                      <div className="ip-history-bar-wrap">
                        <div className="ip-history-bar">
                          <div
                            className="ip-history-bar-fill"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                        <span className="ip-history-pct">{pct}%</span>
                      </div>
                      <div className="ip-history-tags">
                        {clinics.length > 0
                          ? clinics.map((c) => (
                              <span key={c} className="ip-history-tag clinic">
                                {c}
                              </span>
                            ))
                          : tables.map((t) => (
                              <span key={t} className="ip-history-tag table">
                                {TABLE_LABELS[t] || t}
                              </span>
                            ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </>
      )}

      {/* Step 1: Review & Fix */}
      {step === 1 && session && (
        <div className="ip-step-content">
          <div className="nf-file-list">
            {session.files?.map((f, i) => (
              <div key={i} className={`nf-file-chip nf-file-card ${f.status}`}>
                <div className="nf-file-card-header">
                  <span className="nf-file-name">{f.name}</span>
                  {f.clinic && (
                    <span className="nf-file-clinic">{f.clinic}</span>
                  )}
                  {f.status === "ok" && (
                    <>
                      <span className="nf-file-info">
                        {f.rows} rows → {TABLE_LABELS[f.table] || f.table}
                      </span>
                      {f.columns_mapped !== undefined && (
                        <span className="nf-file-info">
                          {f.columns_mapped}/{f.columns_total} cols mapped
                        </span>
                      )}
                      {f.mapping_confidence > 0 && (
                        <span className="nf-file-info">
                          {(f.mapping_confidence * 100).toFixed(0)}% confidence
                        </span>
                      )}
                      {f.mapping_method && (
                        <span className="nf-file-method">
                          {f.mapping_method}
                        </span>
                      )}
                    </>
                  )}
                  {f.status === "error" && (
                    <span
                      className="nf-file-info"
                      style={{ color: "var(--red)" }}
                    >
                      {f.detail}
                    </span>
                  )}
                </div>
                {f.alerts?.map((alert, ai) => (
                  <div key={ai} className="nf-file-alert">
                    ⚠ {alert}
                  </div>
                ))}
                {f.unmapped_columns?.length > 0 && (
                  <UnmappedList columns={f.unmapped_columns} />
                )}
              </div>
            ))}
          </div>

          <div className="nf-table-tabs">
            {Object.entries(session.tables).map(([tname, tdata]) => (
              <button
                key={tname}
                className={`nf-table-tab ${activeTable === tname ? "active" : ""}`}
                onClick={() => {
                  setActiveTable(tname);
                  setPage(0);
                  setEditingCell(null);
                  setPendingEdits({});
                }}
              >
                <span>{TABLE_LABELS[tname] || tname}</span>
                <span className="nf-tab-stats">
                  <span className="nf-tab-clean">{tdata.stats.clean_rows}</span>
                  {tdata.stats.error_rows > 0 && (
                    <span className="nf-tab-err">{tdata.stats.error_rows}</span>
                  )}
                </span>
              </button>
            ))}
          </div>

          {activeTable && tableData && (
            <div className="nf-workspace">
              <div className="nf-stats-bar">
                <div className="nf-stat">
                  <span className="nf-stat-val">{stats.total_rows}</span>
                  <span className="nf-stat-lbl">Total</span>
                </div>
                <div className="nf-stat green">
                  <span className="nf-stat-val">{stats.clean_rows}</span>
                  <span className="nf-stat-lbl">Clean</span>
                </div>
                <div className="nf-stat red">
                  <span className="nf-stat-val">{stats.error_rows}</span>
                  <span className="nf-stat-lbl">Errors</span>
                </div>
                <div className="nf-stat orange">
                  <span className="nf-stat-val">{stats.warning_rows}</span>
                  <span className="nf-stat-lbl">Warnings</span>
                </div>
                <div className="nf-stat-spacer" />
                {Object.keys(pendingEdits).length > 0 && (
                  <button
                    className="btn primary small"
                    onClick={applyAllEdits}
                    disabled={saving}
                  >
                    {saving
                      ? "Saving..."
                      : `Apply ${Object.keys(pendingEdits).length} edits`}
                  </button>
                )}
              </div>

              <div className="nf-toolbar">
                <div className="nf-view-toggle">
                  {["all", "flagged", "clean"].map((m) => (
                    <button
                      key={m}
                      className={`nf-vt-btn ${viewMode === m ? "active" : ""}`}
                      onClick={() => {
                        setViewMode(m);
                        setPage(0);
                      }}
                    >
                      {m === "all"
                        ? `All (${allRows.length})`
                        : m === "flagged"
                          ? `Flagged (${allRows.filter((r) => !r.is_clean).length})`
                          : `Clean (${allRows.filter((r) => r.is_clean).length})`}
                    </button>
                  ))}
                </div>
                <div className="nf-filters">
                  <select
                    className="nf-select"
                    value={filterSeverity}
                    onChange={(e) => {
                      setFilterSeverity(e.target.value);
                      setPage(0);
                    }}
                  >
                    <option value="">All severities</option>
                    <option value="error">Errors only</option>
                    <option value="warning">Warnings only</option>
                  </select>
                </div>
              </div>

              <div className="nf-table-wrap">
                <table className="nf-table">
                  <thead>
                    <tr>
                      <th className="nf-th-status">Status</th>
                      <th className="nf-th-idx">#</th>
                      {fields.map((f) => (
                        <th
                          key={f}
                          className="nf-th-field"
                          onClick={() => {
                            if (sortField === f)
                              setSortDir((d) => (d === "asc" ? "desc" : "asc"));
                            else {
                              setSortField(f);
                              setSortDir("asc");
                            }
                            setPage(0);
                          }}
                        >
                          <span className="nf-th-text">{f}</span>
                          {sortField === f && (
                            <span className="nf-sort-arrow">
                              {sortDir === "asc" ? "↑" : "↓"}
                            </span>
                          )}
                        </th>
                      ))}
                      <th className="nf-th-flags">Flags</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pageRows.map((row) => (
                      <DataRow
                        key={row.idx}
                        row={row}
                        fields={fields}
                        editingCell={editingCell}
                        editValue={editValue}
                        pendingEdits={pendingEdits}
                        onDoubleClick={startEdit}
                        onEditChange={(e) => setEditValue(e.target.value)}
                        onEditBlur={saveEdit}
                        onEditKeyDown={handleKeyDown}
                      />
                    ))}
                  </tbody>
                </table>
              </div>

              {totalPages > 1 && (
                <div className="nf-pagination">
                  <button
                    className="btn small outline"
                    disabled={page === 0}
                    onClick={() => setPage(0)}
                  >
                    First
                  </button>
                  <button
                    className="btn small outline"
                    disabled={page === 0}
                    onClick={() => setPage((p) => p - 1)}
                  >
                    Prev
                  </button>
                  <span className="nf-page-info">
                    Page {page + 1} of {totalPages} ({displayRows.length} rows)
                  </span>
                  <button
                    className="btn small outline"
                    disabled={page >= totalPages - 1}
                    onClick={() => setPage((p) => p + 1)}
                  >
                    Next
                  </button>
                  <button
                    className="btn small outline"
                    disabled={page >= totalPages - 1}
                    onClick={() => setPage(totalPages - 1)}
                  >
                    Last
                  </button>
                </div>
              )}
            </div>
          )}

          <div className="ip-mode-select">
            <p className="ip-mode-label">
              Which rows should proceed to mapping?
            </p>
            <div className="ip-mode-btns">
              <button
                className="ip-mode-btn clean"
                onClick={() => {
                  setPipelineMode("clean");
                  setViewMode("all");
                  setStep(2);
                  setPage(0);
                }}
              >
                <span className="ip-mode-icon">✓</span>
                <span className="ip-mode-text">
                  <strong>Clean rows only</strong>
                  <small>{stats.clean_rows ?? 0} rows pass normalization</small>
                </span>
                <span className="ip-mode-arrow">→</span>
              </button>
              <button
                className="ip-mode-btn all"
                onClick={() => {
                  setPipelineMode("all");
                  setViewMode("all");
                  setStep(2);
                  setPage(0);
                }}
              >
                <span className="ip-mode-icon">⊕</span>
                <span className="ip-mode-text">
                  <strong>All rows (clean + corrupted)</strong>
                  <small>
                    {stats.total_rows ?? 0} total rows including{" "}
                    {stats.error_rows ?? 0} corrupt
                  </small>
                </span>
                <span className="ip-mode-arrow">→</span>
              </button>
            </div>
          </div>

          <div className="ip-nav-bar">
            <button className="btn outline" onClick={reset}>
              Start Over
            </button>
          </div>
        </div>
      )}

      {/* Step 2: Column Mapping */}
      {step === 2 && session && (
        <div className="ip-step-content">
          <div className={`ip-mode-banner ${pipelineMode}`}>
            {pipelineMode === "clean"
              ? `✓ Mapping clean rows only — ${pipelineRowCount.toLocaleString()} rows selected`
              : `⊕ Mapping all rows (clean + corrupted) — ${pipelineRowCount.toLocaleString()} rows selected`}
            <button className="ip-mode-change" onClick={() => setStep(1)}>
              Change
            </button>
          </div>
          <div className="nf-table-tabs">
            {Object.entries(session.tables).map(([tname]) => (
              <button
                key={tname}
                className={`nf-table-tab ${activeTable === tname ? "active" : ""}`}
                onClick={() => {
                  setActiveTable(tname);
                  setMappingEdits({});
                  setPendingEdits({});
                  setPage(0);
                }}
              >
                {TABLE_LABELS[tname] || tname}
              </button>
            ))}
          </div>

          {activeTable && tableData && (
            <div className="nf-workspace">
              {/* Sub-tabs */}
              <div className="mv-sub-tabs">
                <button
                  className={`mv-sub-tab ${mappingViewTab === "mapping" ? "active" : ""}`}
                  onClick={() => setMappingViewTab("mapping")}
                >
                  Column Mapping
                  {unmappedCount > 0 && (
                    <span className="mv-badge orange">{unmappedCount}</span>
                  )}
                </button>
                <button
                  className={`mv-sub-tab ${mappingViewTab === "data" ? "active" : ""}`}
                  onClick={() => setMappingViewTab("data")}
                >
                  Data Preview &amp; Edit
                </button>
                <div className="mv-sub-spacer" />
                <a
                  className="btn small outline"
                  href={exportMappedUrl(session.session_id, activeTable)}
                  download
                >
                  Export All
                </a>
                <a
                  className="btn small outline"
                  href={exportMappedUrl(session.session_id, activeTable, true)}
                  download
                >
                  Export Clean
                </a>
              </div>

              {mappingViewTab === "mapping" && (
                <>
                  <div className="mv-mapping-info">
                    <div className="nf-stat green">
                      <span className="nf-stat-val">{mappedCount}</span>
                      <span className="nf-stat-lbl">Mapped</span>
                    </div>
                    <div className="nf-stat orange">
                      <span className="nf-stat-val">{unmappedCount}</span>
                      <span className="nf-stat-lbl">Unmapped</span>
                    </div>
                    <div className="nf-stat">
                      <span className="nf-stat-val">
                        {sourceColumns.length}
                      </span>
                      <span className="nf-stat-lbl">Source Cols</span>
                    </div>
                    <div className="nf-stat">
                      <span className="nf-stat-val">
                        {availableTargets.length}
                      </span>
                      <span className="nf-stat-lbl">Target Fields</span>
                    </div>
                    <div className="nf-stat-spacer" />
                    {Object.keys(mappingEdits).length > 0 && (
                      <button
                        className="btn primary small"
                        onClick={applyMapping}
                        disabled={savingMapping}
                      >
                        {savingMapping
                          ? "Applying..."
                          : `Apply ${Object.keys(mappingEdits).length} changes`}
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
                        {sourceColumns.map((src) => {
                          const target = mergedMapping[src] || "";
                          const edited = src in mappingEdits;
                          return (
                            <tr
                              key={src}
                              className={
                                !target
                                  ? "mv-row-unmapped"
                                  : edited
                                    ? "mv-row-edited"
                                    : ""
                              }
                            >
                              <td className="mv-src-col">
                                <code>{src}</code>
                              </td>
                              <td className="mv-target-col">
                                <select
                                  className="mv-mapping-select"
                                  value={target}
                                  onChange={(e) =>
                                    setMappingEdits((prev) => ({
                                      ...prev,
                                      [src]: e.target.value,
                                    }))
                                  }
                                >
                                  <option value="">-- unmapped --</option>
                                  {availableTargets.map((f) => (
                                    <option
                                      key={f}
                                      value={f}
                                      disabled={
                                        mappedFields.has(f) &&
                                        mergedMapping[src] !== f
                                      }
                                    >
                                      {f}
                                      {mappedFields.has(f) &&
                                      mergedMapping[src] !== f
                                        ? " (used)"
                                        : ""}
                                    </option>
                                  ))}
                                </select>
                              </td>
                              <td>
                                {target ? (
                                  <span className="pill green">Mapped</span>
                                ) : (
                                  <span className="pill orange">Unmapped</span>
                                )}
                                {edited && (
                                  <span
                                    className="pill blue"
                                    style={{ marginLeft: 4 }}
                                  >
                                    Edited
                                  </span>
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </>
              )}

              {mappingViewTab === "data" && (
                <>
                  <div className="nf-stats-bar">
                    <div className="nf-stat">
                      <span className="nf-stat-val">{allRows.length}</span>
                      <span className="nf-stat-lbl">Rows</span>
                    </div>
                    <div className="nf-stat green">
                      <span className="nf-stat-val">{stats.clean_rows}</span>
                      <span className="nf-stat-lbl">Clean</span>
                    </div>
                    <div className="nf-stat red">
                      <span className="nf-stat-val">{stats.error_rows}</span>
                      <span className="nf-stat-lbl">Errors</span>
                    </div>
                    <div className="nf-stat-spacer" />
                    {Object.keys(pendingEdits).length > 0 && (
                      <button
                        className="btn primary small"
                        onClick={applyAllEdits}
                        disabled={saving}
                      >
                        {saving
                          ? "Saving..."
                          : `Apply ${Object.keys(pendingEdits).length} edits`}
                      </button>
                    )}
                  </div>

                  <div className="nf-table-wrap">
                    <table className="nf-table">
                      <thead>
                        <tr>
                          <th className="nf-th-status">Status</th>
                          <th className="nf-th-idx">#</th>
                          {fields.map((f) => (
                            <th
                              key={f}
                              className="nf-th-field"
                              onClick={() => {
                                if (sortField === f)
                                  setSortDir((d) =>
                                    d === "asc" ? "desc" : "asc",
                                  );
                                else {
                                  setSortField(f);
                                  setSortDir("asc");
                                }
                                setPage(0);
                              }}
                            >
                              <span className="nf-th-text">{f}</span>
                              {sortField === f && (
                                <span className="nf-sort-arrow">
                                  {sortDir === "asc" ? "↑" : "↓"}
                                </span>
                              )}
                            </th>
                          ))}
                          <th className="nf-th-flags">Flags</th>
                        </tr>
                      </thead>
                      <tbody>
                        {pageRows.map((row) => (
                          <DataRow
                            key={row.idx}
                            row={row}
                            fields={fields}
                            editingCell={editingCell}
                            editValue={editValue}
                            pendingEdits={pendingEdits}
                            onDoubleClick={startEdit}
                            onEditChange={(e) => setEditValue(e.target.value)}
                            onEditBlur={saveEdit}
                            onEditKeyDown={handleKeyDown}
                          />
                        ))}
                      </tbody>
                    </table>
                  </div>

                  {totalPages > 1 && (
                    <div className="nf-pagination">
                      <button
                        className="btn small outline"
                        disabled={page === 0}
                        onClick={() => setPage(0)}
                      >
                        First
                      </button>
                      <button
                        className="btn small outline"
                        disabled={page === 0}
                        onClick={() => setPage((p) => p - 1)}
                      >
                        Prev
                      </button>
                      <span className="nf-page-info">
                        Page {page + 1} of {totalPages} ({displayRows.length}{" "}
                        rows)
                      </span>
                      <button
                        className="btn small outline"
                        disabled={page >= totalPages - 1}
                        onClick={() => setPage((p) => p + 1)}
                      >
                        Next
                      </button>
                      <button
                        className="btn small outline"
                        disabled={page >= totalPages - 1}
                        onClick={() => setPage(totalPages - 1)}
                      >
                        Last
                      </button>
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          <div className="ip-nav-bar">
            <button className="btn outline" onClick={() => setStep(1)}>
              ← Back to Review
            </button>
            <button className="btn primary" onClick={() => setStep(3)}>
              Continue to Export →
            </button>
          </div>
        </div>
      )}

      {/* Step 3: Export */}
      {step === 3 && session && (
        <div className="ip-step-content">
          <div className={`ip-mode-banner ${pipelineMode}`}>
            {pipelineMode === "clean"
              ? `✓ Exporting clean rows only — ${pipelineRowCount.toLocaleString()} rows`
              : `⊕ Exporting all rows (clean + corrupted) — ${pipelineRowCount.toLocaleString()} rows`}
          </div>
          <div className="ip-export-summary">
            <div className="ip-export-stat green">
              <span className="ip-export-stat-val">{totalClean}</span>
              <span className="ip-export-stat-lbl">Clean Rows</span>
            </div>
            <div className="ip-export-stat red">
              <span className="ip-export-stat-val">{totalCorrupted}</span>
              <span className="ip-export-stat-lbl">Corrupted Rows</span>
            </div>
            <div className="ip-export-stat">
              <span className="ip-export-stat-val">
                {Object.keys(session.tables).length}
              </span>
              <span className="ip-export-stat-lbl">Tables</span>
            </div>
            <div className="ip-export-stat">
              <span className="ip-export-stat-val">
                {session.files?.length || 0}
              </span>
              <span className="ip-export-stat-lbl">Files Imported</span>
            </div>
          </div>

          <div className="ip-export-actions">
            <div className="ip-export-btn-group">
              <button
                className="btn primary ip-export-btn"
                onClick={handleSaveToDb}
                disabled={dbSaving || !!dbSaveResult}
              >
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  width="18"
                  height="18"
                >
                  <path d="M20 7H4a2 2 0 00-2 2v9a2 2 0 002 2h16a2 2 0 002-2V9a2 2 0 00-2-2z" />
                  <path d="M16 3H8a2 2 0 00-2 2v2h12V5a2 2 0 00-2-2z" />
                  <path d="M12 12v4m-2-2h4" />
                </svg>
                {dbSaving
                  ? "Saving..."
                  : dbSaveResult
                    ? "Saved to Database ✓"
                    : "Save to Database"}
              </button>
              {dbSaving && (
                <button className="btn outline small ip-cancel-btn" onClick={cancelDbSave}>
                  Cancel
                </button>
              )}
            </div>
            <a
              className="btn primary ip-export-btn"
              href={exportSqliteUrl(session.session_id)}
              download
            >
              <svg
                viewBox="0 0 20 20"
                fill="currentColor"
                width="18"
                height="18"
              >
                <path d="M10.75 2.75a.75.75 0 00-1.5 0v8.614L6.295 8.235a.75.75 0 10-1.09 1.03l4.25 4.5a.75.75 0 001.09 0l4.25-4.5a.75.75 0 00-1.09-1.03l-2.955 3.129V2.75z" />
                <path d="M3.5 12.75a.75.75 0 00-1.5 0v2.5A2.75 2.75 0 004.75 18h10.5A2.75 2.75 0 0018 15.25v-2.5a.75.75 0 00-1.5 0v2.5c0 .69-.56 1.25-1.25 1.25H4.75c-.69 0-1.25-.56-1.25-1.25v-2.5z" />
              </svg>
              Download SQLite (epaCC Schema)
            </a>
            <a
              className="btn outline ip-export-btn"
              href={exportMegaUrl(session.session_id)}
              download
            >
              Export All (CSV)
            </a>
          </div>

          {dbSaveResult && (
            <div className="banner ok-banner">
              Saved {dbSaveResult.total_clean ?? dbSaveResult.total_inserted}{" "}
              clean rows to database
              {dbSaveResult.total_corrupted > 0 &&
                ` (${dbSaveResult.total_corrupted} corrupted skipped)`}
            </div>
          )}

          <div className="ip-table-summary">
            {Object.entries(session.tables).map(([tname, tdata]) => (
              <div key={tname} className="ip-table-row">
                <span className="ip-table-name">
                  {TABLE_LABELS[tname] || tname}
                </span>
                <span className="pill green">
                  {tdata.stats.clean_rows} clean
                </span>
                {tdata.stats.error_rows > 0 && (
                  <span className="pill red">
                    {tdata.stats.error_rows} errors
                  </span>
                )}
              </div>
            ))}
          </div>

          <div className="ip-nav-bar">
            <button className="btn outline" onClick={() => setStep(2)}>
              ← Back to Mapping
            </button>
            <button className="btn outline" onClick={reset}>
              Start New Import
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
