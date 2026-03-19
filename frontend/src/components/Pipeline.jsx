import { useState, useEffect, useRef } from 'react'
import { runPipeline, runVerification, runCrossValidation, runRoundtripTest, runClinicHarmonization, runAccuracyTest, getImportLogs } from '../api'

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

const ERROR_FILES = {
  case_data: ['synth_cases.csv', 'synth_cases.xlsx'],
  import_ac_data: ['synth_epaac.csv', 'synth_epaac.xlsx'],
  import_labs_data: ['synth_labs.csv', 'synth_labs.xlsx'],
  import_icd10_data: ['synth_cases_icd10_ops.csv', 'synth_cases_icd10_ops.xlsx'],
  import_device_motion_data: ['synth_device_motion_fall.csv', 'synth_device_motion_fall.xlsx'],
  import_device_1hz_motion_data: ['synth_device_raw_1hz_motion_fall.csv', 'synth_device_raw_1hz_motion_fall.xlsx'],
  import_medication_inpatient_data: ['synth_medication_raw_inpatient.csv', 'synth_medication_raw_inpatient.xlsx'],
  import_nursing_daily_reports_data: ['synth_nursing_daily_reports.csv', 'synth_nursing_daily_reports.xlsx'],
}

const TABS = [
  { id: 'pipeline', label: 'Pipeline', icon: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M3 4.5h14.25M3 9h9.75M3 13.5h5.25m5.25-.75L17.25 9m0 0L21 12.75M17.25 9v12" />
    </svg>
  )},
  { id: 'verify', label: 'Verification', icon: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
  )},
  { id: 'cross', label: 'Cross-Validation', icon: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M7.5 21L3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5" />
    </svg>
  )},
  { id: 'roundtrip', label: 'Round-Trip', icon: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M19.5 12c0-1.232-.046-2.453-.138-3.662a4.006 4.006 0 00-3.7-3.7 48.678 48.678 0 00-7.324 0 4.006 4.006 0 00-3.7 3.7c-.017.22-.032.441-.046.662M19.5 12l3-3m-3 3l-3-3m-12 3c0 1.232.046 2.453.138 3.662a4.006 4.006 0 003.7 3.7 48.656 48.656 0 007.324 0 4.006 4.006 0 003.7-3.7c.017-.22.032-.441.046-.662M4.5 12l3 3m-3-3l-3 3" />
    </svg>
  )},
  { id: 'clinic', label: 'Clinic Harmonize', icon: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M2.25 21h19.5m-18-18v18m10.5-18v18m6-13.5V21M6.75 6.75h.75m-.75 3h.75m-.75 3h.75m3-6h.75m-.75 3h.75m-.75 3h.75M6.75 21v-3.375c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125V21M3 3h12m-.75 4.5H21m-3 4.5h.008v.008H18v-.008zm0 3h.008v.008H18v-.008zm0 3h.008v.008H18v-.008z" />
    </svg>
  )},
  { id: 'accuracy', label: 'Accuracy Test', icon: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M3 13.125C3 12.504 3.504 12 4.125 12h2.25c.621 0 1.125.504 1.125 1.125v6.75C7.5 20.496 6.996 21 6.375 21h-2.25A1.125 1.125 0 013 19.875v-6.75zM9.75 8.625c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125v11.25c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V8.625zM16.5 4.125c0-.621.504-1.125 1.125-1.125h2.25C20.496 3 21 3.504 21 4.125v15.75c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V4.125z" />
    </svg>
  )},
]

export default function Pipeline({ onRunningChange }) {
  const [activeTab, setActiveTab] = useState('pipeline')

  const abortRefs = useRef({})
  const makeAbort = (key) => {
    const controller = new AbortController()
    abortRefs.current[key] = controller
    return controller
  }
  const cancelRun = (key) => abortRefs.current[key]?.abort()
  const clearAbort = (key) => { abortRefs.current[key] = null }

  const [running, setRunning] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [expanded, setExpanded] = useState(null)

  const [verifying, setVerifying] = useState(false)
  const [verifyResult, setVerifyResult] = useState(null)
  const [verifyError, setVerifyError] = useState('')
  const [verifyExpanded, setVerifyExpanded] = useState(null)

  const [validating, setValidating] = useState(false)
  const [cvResult, setCvResult] = useState(null)
  const [cvError, setCvError] = useState('')
  const [cvExpanded, setCvExpanded] = useState(null)

  const [rtRunning, setRtRunning] = useState(false)
  const [rtResult, setRtResult] = useState(null)
  const [rtError, setRtError] = useState('')
  const [rtExpanded, setRtExpanded] = useState(null)

  const [chRunning, setChRunning] = useState(false)
  const [chResult, setChResult] = useState(null)
  const [chError, setChError] = useState('')
  const [chExpanded, setChExpanded] = useState(null)
  const [chFileExpanded, setChFileExpanded] = useState(null)
  const [chDryRun, setChDryRun] = useState(false)
  const [chColExpanded, setChColExpanded] = useState(null)

  const [atRunning, setAtRunning] = useState(false)
  const [atResult, setAtResult] = useState(null)
  const [atError, setAtError] = useState('')
  const [atExpanded, setAtExpanded] = useState(null)
  const [atFieldExpanded, setAtFieldExpanded] = useState(null)

  const [recentLogs, setRecentLogs] = useState([])

  // Load recent logs on mount and after any run completes
  const refreshLogs = () => {
    getImportLogs().then(res => setRecentLogs(res.logs?.slice(0, 5) || [])).catch(() => {})
  }
  useEffect(() => { refreshLogs() }, [])

  const handleRun = async () => {
    const { signal } = makeAbort('pipeline')
    setRunning(true); setError(''); setResult(null)
    onRunningChange?.(true)
    try { setResult(await runPipeline(signal)) }
    catch (e) { if (e.name !== 'AbortError') setError(e.message) }
    clearAbort('pipeline'); setRunning(false); onRunningChange?.(false); refreshLogs()
  }

  const handleVerify = async () => {
    const { signal } = makeAbort('verify')
    setVerifying(true); setVerifyError(''); setVerifyResult(null)
    onRunningChange?.(true)
    try { setVerifyResult(await runVerification(signal)) }
    catch (e) { if (e.name !== 'AbortError') setVerifyError(e.message) }
    clearAbort('verify'); setVerifying(false); onRunningChange?.(false); refreshLogs()
  }

  const handleCrossValidate = async () => {
    const { signal } = makeAbort('cross')
    setValidating(true); setCvError(''); setCvResult(null)
    onRunningChange?.(true)
    try { setCvResult(await runCrossValidation(signal)) }
    catch (e) { if (e.name !== 'AbortError') setCvError(e.message) }
    clearAbort('cross'); setValidating(false); onRunningChange?.(false); refreshLogs()
  }

  const handleRoundtrip = async () => {
    const { signal } = makeAbort('roundtrip')
    setRtRunning(true); setRtError(''); setRtResult(null)
    onRunningChange?.(true)
    try { setRtResult(await runRoundtripTest(signal)) }
    catch (e) { if (e.name !== 'AbortError') setRtError(e.message) }
    clearAbort('roundtrip'); setRtRunning(false); onRunningChange?.(false); refreshLogs()
  }

  const handleClinicHarmonize = async () => {
    const { signal } = makeAbort('clinic')
    setChRunning(true); setChError(''); setChResult(null)
    onRunningChange?.(true)
    try { setChResult(await runClinicHarmonization({ dryRun: chDryRun, signal })) }
    catch (e) { if (e.name !== 'AbortError') setChError(e.message) }
    clearAbort('clinic'); setChRunning(false); onRunningChange?.(false); refreshLogs()
  }

  const handleAccuracyTest = async () => {
    const { signal } = makeAbort('accuracy')
    setAtRunning(true); setAtError(''); setAtResult(null)
    onRunningChange?.(true)
    try { setAtResult(await runAccuracyTest(signal)) }
    catch (e) { if (e.name !== 'AbortError') setAtError(e.message) }
    clearAbort('accuracy'); setAtRunning(false); onRunningChange?.(false); refreshLogs()
  }

  const tables = result?.tables || {}

  return (
    <div className="page">
      <div className="page-top">
        <h1 className="page-title">Data Harmonization</h1>
        <p className="page-subtitle">Process, validate, and verify healthcare data quality</p>
      </div>

      <div className="tab-bar">
        {TABS.map(tab => (
          <button
            key={tab.id}
            className={`tab ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            <span className="tab-icon">{tab.icon}</span>
            <span>{tab.label}</span>
            {tab.id === 'pipeline' && result && <span className="tab-dot done" />}
            {tab.id === 'verify' && verifyResult && <span className="tab-dot done" />}
            {tab.id === 'cross' && cvResult && <span className="tab-dot done" />}
            {tab.id === 'roundtrip' && rtResult && <span className="tab-dot done" />}
            {tab.id === 'clinic' && chResult && <span className="tab-dot done" />}
          </button>
        ))}
      </div>

      {/* ─── Tab: Pipeline (Normalize + Flag) ─── */}
      {activeTab === 'pipeline' && (
        <div className="tab-content">
          <div className="section-header">
            <div>
              <h2>Normalize &amp; Flag</h2>
              <p className="muted">Normalizes all error files and flags data quality issues. No database writes — inspect before importing.</p>
            </div>
            <div className="ip-export-btn-group">
              <button className="btn primary" disabled={running} onClick={handleRun}>
                {running ? <><span className="btn-spinner" /> Running...</> : 'Run Pipeline'}
              </button>
              {running && <button className="btn outline small ip-cancel-btn" onClick={() => cancelRun('pipeline')}>Cancel</button>}
            </div>
          </div>

          {running && <LoadingState text="Normalizing files and detecting data issues..." />}
          {error && <div className="banner err">{error}</div>}

          {result && (
            <>
              <div className="kpi-row">
                <KPI value={(result.summary?.total_rows || 0).toLocaleString()} label="Total Rows" />
                <KPI value={(result.summary?.clean_rows || 0).toLocaleString()} label="Clean" accent="green" />
                <KPI value={(result.summary?.flagged_rows || 0).toLocaleString()} label="Flagged" accent="red" />
                <KPI value={`${result.summary?.clean_pct || 0}%`} label="Clean Rate" accent={result.summary?.clean_pct >= 80 ? 'green' : 'yellow'} />
              </div>

              <div className="card-list">
                {Object.entries(tables).map(([tableName, data]) => {
                  const isOpen = expanded === tableName
                  return (
                    <div key={tableName} className="card">
                      <div className="card-header" onClick={() => setExpanded(isOpen ? null : tableName)}>
                        <div className="card-title-row">
                          <h3>{data.label || TABLE_LABELS[tableName] || tableName}</h3>
                          <span className="card-meta">{(data.total_rows || 0).toLocaleString()} rows</span>
                        </div>
                        <div className="card-badges">
                          <span className="pill green">{(data.clean_rows || 0).toLocaleString()} clean</span>
                          {(data.error_rows || 0) > 0 && (
                            <span className="pill red">{(data.error_rows || 0).toLocaleString()} errors</span>
                          )}
                          {(data.warning_rows || 0) > 0 && (
                            <span className="pill orange">{(data.warning_rows || 0).toLocaleString()} warnings</span>
                          )}
                          <span className="chevron">{isOpen ? '\u25B2' : '\u25BC'}</span>
                        </div>
                      </div>

                      {isOpen && (
                        <div className="card-body">
                          {/* File breakdown */}
                          {data.files && (
                            <div className="tag-row">
                              {Object.entries(data.files).map(([fname, fc]) => (
                                <span key={fname} className={`tag ${fc.flagged > 0 ? 'red' : 'green'}`}>
                                  {fname} ({fc.clean}/{fc.total} clean)
                                </span>
                              ))}
                            </div>
                          )}

                          <div className="stat-grid">
                            <div><span className="stat-label">Total rows</span><span className="stat-val">{(data.total_rows || 0).toLocaleString()}</span></div>
                            <div><span className="stat-label">Clean</span><span className="stat-val txt-green">{(data.clean_rows || 0).toLocaleString()}</span></div>
                            <div><span className="stat-label">Errors</span><span className="stat-val txt-red">{(data.error_rows || 0).toLocaleString()}</span></div>
                            <div><span className="stat-label">Warnings</span><span className="stat-val txt-orange">{(data.warning_rows || 0).toLocaleString()}</span></div>
                          </div>

                          <AccuracyBar pct={data.clean_pct || 0} label={`${data.clean_rows} / ${data.total_rows} rows clean`} />

                          {/* Flag type breakdown */}
                          {data.flag_types && Object.keys(data.flag_types).length > 0 && (
                            <div className="subsection">
                              <h4>Flag Types</h4>
                              <div className="flag-type-list">
                                {Object.entries(data.flag_types).map(([ftype, count]) => (
                                  <div key={ftype} className="flag-type-row">
                                    <span className="flag-type-name">{ftype.replace(/_/g, ' ')}</span>
                                    <span className="flag-type-count">{count}</span>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Flagged rows sample */}
                          {data.flagged_sample?.length > 0 && (
                            <div className="subsection">
                              <h4>Flagged Rows <span className="muted">(sample)</span></h4>
                              <div className="flagged-rows">
                                {data.flagged_sample.slice(0, 15).map((item, i) => (
                                  <div key={i} className="flagged-row-card">
                                    <div className="flagged-row-badges">
                                      {item.flags.map((f, fi) => (
                                        <span key={fi} className={`pill ${f.severity === 'error' ? 'red' : f.severity === 'warning' ? 'orange' : 'blue'}`}>
                                          {f.type.replace(/_/g, ' ')}
                                        </span>
                                      ))}
                                      <span className="muted" style={{fontSize: '0.75rem', marginLeft: 'auto'}}>{item.source_file}</span>
                                    </div>
                                    <div className="flagged-row-details">
                                      {item.flags.map((f, fi) => (
                                        <div key={fi} className="flag-detail">{f.detail}</div>
                                      ))}
                                    </div>
                                    <div className="flagged-row-data">
                                      {Object.entries(item.data).map(([k, v]) => (
                                        <span key={k} className="flagged-field"><b>{k}:</b> {v}</span>
                                      ))}
                                    </div>
                                  </div>
                                ))}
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
      )}

      {/* ─── Tab: Verification ─── */}
      {activeTab === 'verify' && (
        <div className="tab-content">
          <div className="section-header">
            <div>
              <h2>Pipeline Verification</h2>
              <p className="muted">Runs the pipeline on clean files, then compares every DB cell against the source to verify correctness.</p>
            </div>
            <div className="ip-export-btn-group">
              <button className="btn secondary" disabled={verifying} onClick={handleVerify}>
                {verifying ? <><span className="btn-spinner" /> Verifying...</> : 'Run Verification'}
              </button>
              {verifying && <button className="btn outline small ip-cancel-btn" onClick={() => cancelRun('verify')}>Cancel</button>}
            </div>
          </div>

          {verifying && <LoadingState text="Processing clean files and comparing against source..." />}
          {verifyError && <div className="banner err">{verifyError}</div>}

          {verifyResult && (
            <div className="card-list">
              {verifyResult.map((t) => {
                const isExpanded = verifyExpanded === t.table
                const accClass = t.overall_accuracy >= 99 ? 'high' : t.overall_accuracy >= 90 ? 'med' : 'low'
                return (
                  <div key={t.table} className="card">
                    <div className="card-header" onClick={() => setVerifyExpanded(isExpanded ? null : t.table)}>
                      <div className="card-title-row">
                        <h3>{t.label}</h3>
                        <span className="card-meta">{t.db_rows ?? 0} rows in DB</span>
                      </div>
                      <div className="card-badges">
                        <span className={`accuracy-pill ${accClass}`}>{t.overall_accuracy}%</span>
                        <span className="pill green">{t.correct_cells} correct</span>
                        {t.wrong_cells > 0 && <span className="pill red">{t.wrong_cells} wrong</span>}
                        <span className="chevron">{isExpanded ? '\u25B2' : '\u25BC'}</span>
                      </div>
                    </div>

                    {isExpanded && (
                      <div className="card-body">
                        <div className="tag-row">
                          <span className="tag green">Source: {t.file}</span>
                        </div>
                        <div className="stat-grid">
                          <div><span className="stat-label">Source rows</span><span className="stat-val">{t.source_rows}</span></div>
                          <div><span className="stat-label">DB rows</span><span className="stat-val">{t.db_rows}</span></div>
                          <div><span className="stat-label">Matched keys</span><span className="stat-val">{t.matched_keys}</span></div>
                          <div><span className="stat-label">Missing from DB</span><span className="stat-val">{t.missing_from_db}</span></div>
                        </div>

                        <AccuracyBar pct={t.overall_accuracy} label={`${t.correct_cells} / ${t.total_cells} cells correct`} />

                        <div className="subsection">
                          <h4>Per-Field Accuracy</h4>
                          <div className="tbl-wrap">
                            <table className="tbl">
                              <thead>
                                <tr>
                                  <th>Field</th>
                                  <th>Total</th>
                                  <th>Correct</th>
                                  <th>Wrong</th>
                                  <th>Accuracy</th>
                                  <th></th>
                                </tr>
                              </thead>
                              <tbody>
                                {t.field_results?.map(f => (
                                  <tr key={f.field} className={f.wrong > 0 ? 'row-warn' : ''}>
                                    <td><code>{f.field}</code></td>
                                    <td>{f.total}</td>
                                    <td>{f.correct}</td>
                                    <td className={f.wrong > 0 ? 'txt-red' : ''}>{f.wrong}</td>
                                    <td>
                                      <div className="mini-bar-wrap">
                                        <div className="mini-bar-track">
                                          <div className="mini-bar" style={{
                                            width: `${f.accuracy}%`,
                                            background: f.accuracy >= 99 ? 'var(--green)' : f.accuracy >= 90 ? 'var(--yellow)' : 'var(--red)',
                                          }} />
                                        </div>
                                        <span>{f.accuracy}%</span>
                                      </div>
                                    </td>
                                    <td className="mismatch-cell">
                                      {f.mismatches?.slice(0, 2).map((m, i) => (
                                        <div key={i} className="mismatch-line">
                                          <span className="mismatch-key">{m.key}:</span>
                                          <span className="val-expected">{m.expected || '\u2205'}</span>
                                          <span className="arrow">{'\u2192'}</span>
                                          <span className="val-got">{m.got || '\u2205'}</span>
                                        </div>
                                      ))}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>

                        {t.mismatch_sample?.length > 0 && (
                          <div className="subsection">
                            <h4>Mismatch Details <span className="muted">({t.wrong_cells} total)</span></h4>
                            <div className="tbl-wrap">
                              <table className="tbl">
                                <thead>
                                  <tr><th>Key</th><th>Field</th><th>Expected</th><th>Got</th></tr>
                                </thead>
                                <tbody>
                                  {t.mismatch_sample.slice(0, 20).map((m, i) => (
                                    <tr key={i}>
                                      <td>{m.key}</td>
                                      <td><code>{m.field}</code></td>
                                      <td className="cell-expected">{m.expected || '\u2205'}</td>
                                      <td className="cell-got">{m.got || '\u2205'}</td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}

      {/* ─── Tab: Cross-Validation ─── */}
      {activeTab === 'cross' && (
        <div className="tab-content">
          <div className="section-header">
            <div>
              <h2>Cross-Validation</h2>
              <p className="muted">Validates via ground-truth comparison, cross-table joins, referential integrity, duplicate detection, and medical sanity checks.</p>
            </div>
            <div className="ip-export-btn-group">
              <button className="btn secondary" disabled={validating} onClick={handleCrossValidate}>
                {validating ? <><span className="btn-spinner" /> Validating...</> : 'Run Cross-Validation'}
              </button>
              {validating && <button className="btn outline small ip-cancel-btn" onClick={() => cancelRun('cross')}>Cancel</button>}
            </div>
          </div>

          {validating && <LoadingState text="Running cross-validation checks against the DB..." />}
          {cvError && <div className="banner err">{cvError}</div>}

          {cvResult && (
            <>
              <div className="kpi-row">
                <KPI value={`${cvResult.summary.score}%`} label="Overall Score" accent={cvResult.summary.score >= 90 ? 'green' : 'red'} />
                <KPI value={cvResult.summary.passed} label="Checks Passed" accent="green" />
                <KPI value={cvResult.summary.failed} label="Checks Failed" accent={cvResult.summary.failed > 0 ? 'red' : undefined} />
                <KPI value={cvResult.summary.total_checks} label="Total Checks" />
              </div>

              <div className="card-list">
                {[
                  { key: 'ground_truth', title: 'Ground Truth vs DB', icon: 'GT' },
                  { key: 'cross_table_joins', title: 'Cross-Table Joins', icon: 'JN' },
                  { key: 'referential_integrity', title: 'Referential Integrity', icon: 'RI' },
                  { key: 'duplicate_check', title: 'Duplicate Detection', icon: 'DK' },
                  { key: 'medical_sanity', title: 'Medical Sanity', icon: 'MS' },
                ].map(section => {
                  const data = cvResult[section.key]
                  const checks = data?.checks || []
                  const allPassed = checks.every(c => c.passed)
                  const isOpen = cvExpanded === section.key

                  return (
                    <div key={section.key} className="card">
                      <div className="card-header" onClick={() => setCvExpanded(isOpen ? null : section.key)}>
                        <div className="card-title-row">
                          <span className="section-icon">{section.icon}</span>
                          <h3>{section.title}</h3>
                          <span className="card-meta">{checks.length} checks</span>
                        </div>
                        <div className="card-badges">
                          <span className={`pill ${allPassed ? 'green' : 'red'}`}>
                            {allPassed ? 'ALL PASSED' : `${checks.filter(c => !c.passed).length} FAILED`}
                          </span>
                          <span className="chevron">{isOpen ? '\u25B2' : '\u25BC'}</span>
                        </div>
                      </div>

                      {isOpen && (
                        <div className="card-body">
                          {checks.map((check, i) => (
                            <div key={i} className={`check-row ${check.passed ? '' : 'check-fail'}`}>
                              <div className="check-header">
                                <span className={`check-badge ${check.passed ? 'pass' : 'fail'}`}>
                                  {check.passed ? 'PASS' : 'FAIL'}
                                </span>
                                <span className="check-name">{check.name}</span>
                              </div>
                              <div className="check-stats">
                                {Object.entries(check)
                                  .filter(([k, v]) => !['name', 'passed', 'mismatches', 'conflict_samples',
                                    'contradiction_samples', 'samples', 'outlier_samples', 'invalid_samples'].includes(k)
                                    && (typeof v === 'number' || typeof v === 'string'))
                                  .map(([k, v]) => (
                                    <span key={k} className="check-stat">
                                      <strong>{k.replace(/_/g, ' ')}:</strong> {typeof v === 'number' && v > 999 ? v.toLocaleString() : v}
                                    </span>
                                  ))}
                              </div>

                              {(check.mismatches?.length > 0 || check.conflict_samples?.length > 0 ||
                                check.contradiction_samples?.length > 0 || check.samples?.length > 0 ||
                                check.outlier_samples?.length > 0 || check.invalid_samples?.length > 0) && (
                                <div className="check-samples">
                                  {(check.mismatches || check.conflict_samples || check.contradiction_samples ||
                                    check.samples || check.outlier_samples || check.invalid_samples || [])
                                    .slice(0, 5)
                                    .map((s, j) => (
                                      <div key={j} className="sample-row">
                                        {Object.entries(s).map(([k, v]) => (
                                          <span key={k}>
                                            <strong>{k}:</strong> {Array.isArray(v) ? v.join(', ') : String(v)}
                                          </span>
                                        ))}
                                      </div>
                                    ))}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            </>
          )}
        </div>
      )}

      {/* ─── Tab: Round-Trip ─── */}
      {activeTab === 'roundtrip' && (
        <div className="tab-content">
          <div className="section-header">
            <div>
              <h2>Round-Trip Proof</h2>
              <p className="muted">Generates clean data, corrupts it with real error patterns, runs the pipeline, and verifies every recovered row matches the original.</p>
            </div>
            <div className="ip-export-btn-group">
              <button className="btn primary" disabled={rtRunning} onClick={handleRoundtrip}>
                {rtRunning ? <><span className="btn-spinner" /> Testing...</> : 'Run Round-Trip Test'}
              </button>
              {rtRunning && <button className="btn outline small ip-cancel-btn" onClick={() => cancelRun('roundtrip')}>Cancel</button>}
            </div>
          </div>

          {rtRunning && <LoadingState text="Generating clean data, corrupting it, running pipeline, comparing..." />}
          {rtError && <div className="banner err">{rtError}</div>}

          {rtResult && (
            <>
              <div className="kpi-row">
                <KPI value={`${rtResult.summary.overall_accuracy}%`} label="Cell Accuracy" accent={rtResult.summary.all_passed ? 'green' : 'red'} />
                <KPI value={`${rtResult.summary.tables_passed}/${rtResult.summary.tables_total}`} label="Tables Passed" />
                <KPI value={rtResult.summary.total_cells_compared.toLocaleString()} label="Cells Compared" />
                <KPI value={rtResult.summary.total_phantom_keys} label="Phantom Keys" accent={rtResult.summary.total_phantom_keys > 0 ? 'red' : undefined} />
              </div>

              <p className="info-line">Pipeline converged in <strong>{rtResult.iterations}</strong> iterations</p>

              <div className="card-list">
                {Object.entries(rtResult.tables).map(([key, t]) => {
                  const isOpen = rtExpanded === key
                  return (
                    <div key={key} className="card">
                      <div className="card-header" onClick={() => setRtExpanded(isOpen ? null : key)}>
                        <div className="card-title-row">
                          <h3>{t.label}</h3>
                          <span className="card-meta">
                            {t.clean_rows} clean {'\u2192'} {t.corrupted_rows} corrupted {'\u2192'} {t.db_rows} recovered
                          </span>
                        </div>
                        <div className="card-badges">
                          <span className={`accuracy-pill ${t.cell_accuracy >= 99 ? 'high' : t.cell_accuracy >= 90 ? 'med' : 'low'}`}>
                            {t.cell_accuracy}%
                          </span>
                          <span className={`pill ${t.phantom_keys === 0 ? 'green' : 'red'}`}>
                            {t.phantom_keys === 0 ? 'No phantoms' : `${t.phantom_keys} phantom keys`}
                          </span>
                          <span className={`pill ${t.passed ? 'green' : 'red'}`}>
                            {t.passed ? 'PASSED' : 'FAILED'}
                          </span>
                          <span className="chevron">{isOpen ? '\u25B2' : '\u25BC'}</span>
                        </div>
                      </div>

                      {isOpen && (
                        <div className="card-body">
                          <div className="stat-grid">
                            <div><span className="stat-label">Clean rows</span><span className="stat-val">{t.clean_rows}</span></div>
                            <div><span className="stat-label">Corrupted rows</span><span className="stat-val">{t.corrupted_rows}</span></div>
                            <div><span className="stat-label">DB rows</span><span className="stat-val">{t.db_rows}</span></div>
                            <div><span className="stat-label">Clean keys</span><span className="stat-val">{t.clean_keys}</span></div>
                            <div><span className="stat-label">DB keys</span><span className="stat-val">{t.db_keys}</span></div>
                            <div><span className="stat-label">Overlap keys</span><span className="stat-val">{t.overlap_keys}</span></div>
                            <div><span className="stat-label">Recovery rate</span><span className="stat-val">{t.recovery_rate}%</span></div>
                            <div><span className="stat-label">Phantom keys</span><span className="stat-val">{t.phantom_keys}</span></div>
                          </div>

                          <AccuracyBar pct={t.cell_accuracy} label={`${t.matching_cells.toLocaleString()} / ${t.total_cells.toLocaleString()} cells match original`} />

                          {t.phantom_samples?.length > 0 && (
                            <div className="check-samples">
                              <strong>Phantom key samples:</strong> {t.phantom_samples.join(', ')}
                            </div>
                          )}

                          {t.mismatches?.length > 0 && (
                            <div className="subsection">
                              <h4>Mismatches <span className="muted">({t.wrong_cells} cells)</span></h4>
                              <div className="tbl-wrap">
                                <table className="tbl">
                                  <thead>
                                    <tr><th>Key</th><th>Field</th><th>Original</th><th>DB</th></tr>
                                  </thead>
                                  <tbody>
                                    {t.mismatches.map((m, i) => (
                                      <tr key={i}>
                                        <td>{m.key}</td>
                                        <td><code>{m.field}</code></td>
                                        <td className="cell-expected">{m.clean || '\u2205'}</td>
                                        <td className="cell-got">{m.db || '\u2205'}</td>
                                      </tr>
                                    ))}
                                  </tbody>
                                </table>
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
      )}
      {/* ─── Tab: Clinic Harmonization ─── */}
      {activeTab === 'clinic' && (
        <div className="tab-content">
          <div className="section-header">
            <div>
              <h2>Multi-Clinic Harmonization</h2>
              <p className="muted">Ingests data from 4 clinics with heterogeneous schemas (different headers, no headers, PDF). Uses content-based heuristics to infer column mappings.</p>
            </div>
            <div className="action-group">
              <label className="toggle-label">
                <input
                  type="checkbox"
                  checked={chDryRun}
                  onChange={e => setChDryRun(e.target.checked)}
                  disabled={chRunning}
                />
                <span className="toggle-text">Dry Run</span>
                <span className="toggle-hint">(test without saving)</span>
              </label>
              <button className="btn primary" disabled={chRunning} onClick={handleClinicHarmonize}>
                {chRunning ? <><span className="btn-spinner" /> Processing...</> : chDryRun ? 'Test Harmonization' : 'Run Harmonization'}
              </button>
              {chRunning && <button className="btn outline small ip-cancel-btn" onClick={() => cancelRun('clinic')}>Cancel</button>}
            </div>
          </div>

          {chResult?.dry_run && (
            <div className="banner warn">
              Dry Run: No data was written to the database. Row counts show what would be inserted.
            </div>
          )}

          {chRunning && <LoadingState text="Scanning clinic files, inferring schemas, normalizing data..." />}
          {chError && <div className="banner err">{chError}</div>}

          {chResult && (
            <>
              <div className="kpi-row">
                <KPI value={chResult.summary.total_files} label="Files Processed" />
                <KPI value={chResult.summary.total_rows_inserted.toLocaleString()} label="Rows Inserted" accent="green" />
                <KPI value={chResult.summary.total_rows_failed.toLocaleString()} label="Rows Failed" accent={chResult.summary.total_rows_failed > 0 ? 'red' : undefined} />
                <KPI value={Object.keys(chResult.clinics || {}).length} label="Clinics" />
              </div>

              {chResult.summary.low_confidence_alerts?.length > 0 && (
                <div className="banner warn">
                  {chResult.summary.low_confidence_alerts.map((a, i) => <div key={i}>{a}</div>)}
                </div>
              )}

              <div className="card-list">
                {Object.entries(chResult.clinics || {}).map(([clinicName, files]) => {
                  const isOpen = chExpanded === clinicName
                  const totalInserted = Object.values(files).reduce((s, f) => s + (f.rows_inserted || 0), 0)
                  const totalFailed = Object.values(files).reduce((s, f) => s + (f.rows_failed || 0), 0)
                  const fileCount = Object.keys(files).length

                  return (
                    <div key={clinicName} className="card">
                      <div className="card-header" onClick={() => setChExpanded(isOpen ? null : clinicName)}>
                        <div className="card-title-row">
                          <h3>{clinicName.replace('_', ' ').replace(/\b\w/g, c => c.toUpperCase())}</h3>
                          <span className="card-meta">{fileCount} files</span>
                        </div>
                        <div className="card-badges">
                          <span className="pill green">{totalInserted.toLocaleString()} inserted</span>
                          {totalFailed > 0 && <span className="pill red">{totalFailed.toLocaleString()} failed</span>}
                          <span className="chevron">{isOpen ? '\u25B2' : '\u25BC'}</span>
                        </div>
                      </div>

                      {isOpen && (
                        <div className="card-body">
                          {Object.entries(files).map(([dtype, f]) => {
                            const fileKey = `${clinicName}__${dtype}`
                            const fileOpen = chFileExpanded === fileKey
                            const confPct = (f.mapping_confidence * 100).toFixed(0)
                            const confClass = f.mapping_confidence >= 0.9 ? 'high' : f.mapping_confidence >= 0.75 ? 'med' : 'low'
                            const statusOk = f.status === 'ok' || f.status === 'dry_run'

                            return (
                              <div key={dtype} className={`check-row ${statusOk ? '' : 'check-fail'}`}>
                                <div
                                  className="check-header"
                                  style={{ cursor: 'pointer' }}
                                  onClick={() => setChFileExpanded(fileOpen ? null : fileKey)}
                                >
                                  <span className={`check-badge ${statusOk ? 'pass' : 'fail'}`}>
                                    {statusOk ? 'OK' : f.status?.toUpperCase()}
                                  </span>
                                  <span className="check-name">{f.filename}</span>
                                  {f.method && <span className={`tag ${f.method === 'alias' ? 'green' : 'blue'}`}>{f.method}</span>}
                                  {f.table && <span className="tag">{TABLE_LABELS[f.table] || f.table}</span>}
                                  <span className={`accuracy-pill ${confClass}`}>{confPct}%</span>
                                  <span className="chevron" style={{ marginLeft: 'auto' }}>{fileOpen ? '\u25B2' : '\u25BC'}</span>
                                </div>
                                <div className="check-stats">
                                  <span className="check-stat"><strong>inserted:</strong> {(f.rows_inserted || 0).toLocaleString()}</span>
                                  {f.rows_failed > 0 && <span className="check-stat txt-red"><strong>failed:</strong> {f.rows_failed}</span>}
                                </div>
                                {f.alerts?.length > 0 && (
                                  <div className="check-samples">
                                    {f.alerts.map((a, i) => <div key={i}>{a}</div>)}
                                  </div>
                                )}

                                {fileOpen && (
                                  <div className="file-detail">
                                    {/* ── Confidence Breakdown ── */}
                                    {f.confidence_breakdown && (
                                      <div className="subsection">
                                        <h4>Confidence Score Calculation</h4>
                                        <div className="check-samples">
                                          <div className="confidence-formula">
                                            <strong>Formula:</strong> <code>{f.confidence_breakdown.formula}</code>
                                          </div>
                                        </div>
                                        <div className="tbl-wrap" style={{ marginTop: 10 }}>
                                          <table className="tbl">
                                            <thead>
                                              <tr>
                                                <th>Source Column</th>
                                                <th>Mapped To</th>
                                                <th>Weight</th>
                                                <th></th>
                                              </tr>
                                            </thead>
                                            <tbody>
                                              {Object.entries(f.confidence_breakdown.columns || {}).map(([col, score]) => (
                                                <tr key={col}>
                                                  <td><code>{col}</code></td>
                                                  <td><code>{f.column_mapping?.[col] || '\u2014'}</code></td>
                                                  <td style={{ fontWeight: 600, fontVariantNumeric: 'tabular-nums' }}>{score.toFixed(2)}</td>
                                                  <td>
                                                    <div className="mini-bar-wrap">
                                                      <div className="mini-bar-track">
                                                        <div className="mini-bar" style={{
                                                          width: `${score * 100}%`,
                                                          background: score >= 0.9 ? 'var(--green)' : score >= 0.7 ? 'var(--yellow)' : 'var(--red)',
                                                        }} />
                                                      </div>
                                                    </div>
                                                  </td>
                                                </tr>
                                              ))}
                                            </tbody>
                                          </table>
                                        </div>
                                      </div>
                                    )}

                                    {/* ── Column Mapping Dictionary ── */}
                                    {f.column_mapping && (
                                      <div className="subsection">
                                        <h4>Column Mapping <span className="muted">({Object.keys(f.column_mapping).length} columns)</span></h4>
                                        <div className="tbl-wrap">
                                          <table className="tbl">
                                            <thead>
                                              <tr>
                                                <th>Source Column</th>
                                                <th></th>
                                                <th>Schema Field</th>
                                                <th>Sample Data</th>
                                              </tr>
                                            </thead>
                                            <tbody>
                                              {Object.entries(f.column_mapping).map(([src, target]) => {
                                                const samples = f.mapped_column_samples?.[src] || []
                                                const colKey = `${fileKey}__${src}`
                                                const isColOpen = chColExpanded === colKey
                                                const previewCount = 2

                                                return (
                                                  <tr key={src} className={isColOpen ? 'row-expanded' : ''} style={{ cursor: samples.length > previewCount ? 'pointer' : undefined }} onClick={() => {
                                                    if (samples.length > previewCount) setChColExpanded(isColOpen ? null : colKey)
                                                  }}>
                                                    <td><code>{src}</code></td>
                                                    <td className="arrow">{'\u2192'}</td>
                                                    <td><code>{target}</code></td>
                                                    <td className="sample-cell">
                                                      {samples.length === 0
                                                        ? <span className="muted">{'\u2205'}</span>
                                                        : <>
                                                            <span className="sample-vals">
                                                              {(isColOpen ? samples : samples.slice(0, previewCount)).map((v, vi) => (
                                                                <span key={vi} className="sample-chip">{v}</span>
                                                              ))}
                                                            </span>
                                                            {samples.length > previewCount && !isColOpen && (
                                                              <span className="sample-more">+{samples.length - previewCount}</span>
                                                            )}
                                                          </>
                                                      }
                                                    </td>
                                                  </tr>
                                                )
                                              })}
                                            </tbody>
                                          </table>
                                        </div>
                                      </div>
                                    )}

                                    {/* ── Unmapped / Dropped Columns ── */}
                                    {f.unmapped_column_details?.length > 0 && (
                                      <div className="subsection">
                                        <h4>Unmapped / Dropped Columns <span className="muted">({f.unmapped_column_details.length})</span></h4>
                                        <div className="tbl-wrap">
                                          <table className="tbl tbl-error">
                                            <thead>
                                              <tr>
                                                <th>Column</th>
                                                <th>Non-Empty</th>
                                                <th>Reason</th>
                                                <th>Sample Values</th>
                                              </tr>
                                            </thead>
                                            <tbody>
                                              {f.unmapped_column_details.map((ud, i) => (
                                                <tr key={i}>
                                                  <td><code>{ud.column}</code></td>
                                                  <td>{ud.non_empty_count} / {ud.total_rows}</td>
                                                  <td>{ud.reason}</td>
                                                  <td>{ud.sample_values?.length > 0 ? ud.sample_values.join(', ') : '\u2205'}</td>
                                                </tr>
                                              ))}
                                            </tbody>
                                          </table>
                                        </div>
                                      </div>
                                    )}

                                    {/* ── No verbose data message ── */}
                                    {!f.confidence_breakdown && !f.column_mapping && (
                                      <div className="check-samples">
                                        No verbose detail available for this file.
                                      </div>
                                    )}
                                  </div>
                                )}
                              </div>
                            )
                          })}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            </>
          )}
        </div>
      )}

      {/* ═══ Section 6: Accuracy Test ═══ */}
      {activeTab === 'accuracy' && (
        <div className="section">
          <div className="section-header">
            <h2>Accuracy Test — Error Pipeline vs Ground Truth</h2>
            <div className="ip-export-btn-group">
            <button className="btn btn-primary" onClick={handleAccuracyTest} disabled={atRunning}>
              {atRunning ? 'Running...' : 'Run Accuracy Test'}
            </button>
            {atRunning && <button className="btn outline small ip-cancel-btn" onClick={() => cancelRun('accuracy')}>Cancel</button>}
          </div>
          </div>
          <p className="section-desc">
            Runs the full error pipeline on corrupted test data, then compares every recovered cell
            against the clean ground truth dataset to measure mapping accuracy.
          </p>

          {atRunning && <LoadingState text="Running error pipeline + ground truth comparison... This may take a minute." />}
          {atError && <div className="error-banner">{atError}</div>}

          {atResult && !atRunning && (
            <>
              {/* Overall summary KPIs */}
              <div className="kpi-row">
                <KPI
                  value={`${atResult.overall_accuracy}%`}
                  label="Overall Accuracy"
                  accent={atResult.overall_accuracy >= 99 ? 'green' : atResult.overall_accuracy >= 90 ? 'yellow' : 'red'}
                />
                <KPI value={atResult.overall_total_cells?.toLocaleString()} label="Total Cells Compared" />
                <KPI value={atResult.overall_correct_cells?.toLocaleString()} label="Correct Cells" accent="green" />
                <KPI value={atResult.overall_wrong_cells?.toLocaleString()} label="Wrong Cells" accent={atResult.overall_wrong_cells > 0 ? 'red' : 'green'} />
                <KPI value={`${atResult.pipeline_iterations}`} label="Pipeline Iterations" />
              </div>

              {/* Per-table results */}
              <div className="cv-list">
                {atResult.tables?.map((t, i) => (
                  <div key={i} className="cv-check">
                    <div className="cv-check-header" onClick={() => setAtExpanded(atExpanded === i ? null : i)}>
                      <div className="cv-check-left">
                        <span className={`cv-indicator ${t.overall_accuracy >= 99 ? 'pass' : t.overall_accuracy >= 90 ? 'warn' : 'fail'}`}>
                          {t.overall_accuracy >= 99 ? 'PASS' : t.overall_accuracy >= 90 ? 'WARN' : 'FAIL'}
                        </span>
                        <span className="cv-check-name">{t.label}</span>
                      </div>
                      <div className="cv-check-right">
                        <span className="at-stat">{t.overall_accuracy}% accuracy</span>
                        <span className="at-stat-dim">{t.matched_keys}/{t.clean_rows} keys recovered</span>
                        <span className="cv-toggle">{atExpanded === i ? '\u2212' : '+'}</span>
                      </div>
                    </div>

                    {atExpanded === i && (
                      <div className="cv-check-body">
                        {/* Table-level stats */}
                        <div className="at-stats-grid">
                          <div className="at-stat-card">
                            <span className="at-stat-val">{t.error_rows_ingested}</span>
                            <span className="at-stat-lbl">Error Rows Ingested</span>
                          </div>
                          <div className="at-stat-card">
                            <span className="at-stat-val">{t.rows_inserted}</span>
                            <span className="at-stat-lbl">Rows Inserted</span>
                          </div>
                          <div className="at-stat-card">
                            <span className="at-stat-val">{t.corrupted_dropped}</span>
                            <span className="at-stat-lbl">Corrupted Dropped</span>
                          </div>
                          <div className="at-stat-card">
                            <span className="at-stat-val">{t.recovery_rate}%</span>
                            <span className="at-stat-lbl">Key Recovery Rate</span>
                          </div>
                          <div className="at-stat-card">
                            <span className="at-stat-val">{t.missing_from_db}</span>
                            <span className="at-stat-lbl">Missing from DB</span>
                          </div>
                          <div className="at-stat-card">
                            <span className="at-stat-val">{t.extra_in_db}</span>
                            <span className="at-stat-lbl">Extra in DB</span>
                          </div>
                        </div>

                        {/* Per-field accuracy */}
                        <h4 className="at-field-title">Per-Field Accuracy</h4>
                        <div className="at-field-list">
                          {t.field_results?.map((f, fi) => (
                            <div key={fi} className="at-field-row">
                              <div
                                className="at-field-header"
                                onClick={() => setAtFieldExpanded(atFieldExpanded === `${i}-${fi}` ? null : `${i}-${fi}`)}
                              >
                                <span className="at-field-name">{f.field}</span>
                                <div className="at-field-bar-wrap">
                                  <div className="at-field-bar">
                                    <div
                                      className="at-field-bar-fill"
                                      style={{
                                        width: `${f.accuracy}%`,
                                        background: f.accuracy >= 99 ? 'var(--green)' : f.accuracy >= 90 ? 'var(--yellow)' : 'var(--red)',
                                      }}
                                    />
                                  </div>
                                  <span className="at-field-pct">{f.accuracy}%</span>
                                  <span className="at-field-counts">{f.correct}/{f.total}</span>
                                </div>
                              </div>
                              {atFieldExpanded === `${i}-${fi}` && f.mismatches?.length > 0 && (
                                <div className="at-field-mismatches">
                                  <MiniTable
                                    rows={f.mismatches}
                                    cols={['key', 'expected', 'got']}
                                    variant="error"
                                  />
                                </div>
                              )}
                            </div>
                          ))}
                        </div>

                        {/* Mismatch samples */}
                        {t.mismatch_sample?.length > 0 && (
                          <div className="at-mismatch-section">
                            <h4>Mismatch Samples</h4>
                            <MiniTable
                              rows={t.mismatch_sample}
                              cols={['key', 'field', 'expected', 'got']}
                              variant="error"
                            />
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {/* ── Recent Imports Log ── */}
      {recentLogs.length > 0 && (
        <div className="recent-imports">
          <h2>Recent Imports</h2>
          <div className="recent-list">
            {recentLogs.map(log => {
              const dateStr = new Date(log.started_at).toLocaleString()
              return (
                <div key={log.id} className="recent-item">
                  <span className="log-type-dot" style={{ background: {
                    pipeline: '#2563eb', verification: '#16a34a',
                    cross_validation: '#ca8a04', roundtrip: '#7c3aed',
                  }[log.run_type] || '#6b7280' }} />
                  <span className="recent-type">{log.run_type_label}</span>
                  <span className="recent-date">{dateStr}</span>
                  <span className="recent-stats">
                    {log.rows_inserted > 0 && <span className="badge ok">{log.rows_inserted.toLocaleString()} rows</span>}
                    {log.rows_failed > 0 && <span className="badge failed">{log.rows_failed} rejected</span>}
                    <span className={`badge ${log.status === 'ok' ? 'ok' : 'warn'}`}>
                      {log.status === 'ok' ? 'Success' : 'Warning'}
                    </span>
                  </span>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

/* ─── Shared sub-components ─── */

function KPI({ value, label, accent }) {
  return (
    <div className={`kpi ${accent ? `kpi-${accent}` : ''}`}>
      <span className="kpi-value">{value}</span>
      <span className="kpi-label">{label}</span>
    </div>
  )
}

function AccuracyBar({ pct, label }) {
  return (
    <div className="accuracy-bar-wrap">
      <div className="accuracy-track">
        <div className="accuracy-fill" style={{ width: `${pct}%` }} />
      </div>
      <span className="accuracy-label">{label}</span>
    </div>
  )
}

function MiniTable({ rows, cols, variant }) {
  if (!rows?.length) return null
  const columns = cols || Object.keys(rows[0])
  return (
    <div className="tbl-wrap">
      <table className={`tbl ${variant === 'error' ? 'tbl-error' : ''}`}>
        <thead>
          <tr>{columns.map(k => <th key={k}>{k}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {columns.map((k, j) => <td key={j}>{row[k] ?? ''}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function DataTable({ rows, variant }) {
  if (!rows?.length) return null
  const cols = Object.keys(rows[0])
  return (
    <div className="tbl-wrap">
      <table className={`tbl ${variant === 'error' ? 'tbl-error' : ''}`}>
        <thead>
          <tr>{cols.map(k => <th key={k}>{k}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {cols.map((k, j) => <td key={j}>{row[k] ?? ''}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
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
