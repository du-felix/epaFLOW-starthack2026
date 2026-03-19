import { useState, useEffect } from 'react'
import { runPipeline, runVerification, runCrossValidation, runRoundtripTest, getStats, getImportLogs } from '../api'

const TABLE_LABELS = {
  import_labs_data: 'Lab Results',
  import_icd10_data: 'ICD-10 / OPS',
  import_device_motion_data: 'Device Motion (Hourly)',
  import_device_1hz_motion_data: 'Device Motion (1Hz)',
  import_medication_inpatient_data: 'Medications',
  import_nursing_daily_reports_data: 'Nursing Reports',
}

const ERROR_FILES = {
  import_labs_data: ['synth_labs.csv', 'synth_labs.xlsx'],
  import_icd10_data: ['synth_cases_icd10_ops.csv', 'synth_cases_icd10_ops.xlsx'],
  import_device_motion_data: ['synth_device_motion_fall.csv', 'synth_device_motion_fall.xlsx'],
  import_device_1hz_motion_data: ['synth_device_raw_1hz_motion_fall.csv', 'synth_device_raw_1hz_motion_fall.xlsx'],
  import_medication_inpatient_data: ['synth_medication_raw_inpatient.csv', 'synth_medication_raw_inpatient.xlsx'],
  import_nursing_daily_reports_data: ['synth_nursing_daily_reports.csv', 'synth_nursing_daily_reports.xlsx'],
}

export default function Pipeline() {
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState(null)
  const [stats, setStats] = useState(null)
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
  const [recentLogs, setRecentLogs] = useState([])

  // Load recent logs on mount and after any run completes
  const refreshLogs = () => {
    getImportLogs().then(res => setRecentLogs(res.logs?.slice(0, 5) || [])).catch(() => {})
  }
  useEffect(() => { refreshLogs() }, [])
  const [rtExpanded, setRtExpanded] = useState(null)

  const handleRun = async () => {
    setRunning(true)
    setError('')
    setResult(null)
    setStats(null)
    try {
      const res = await runPipeline()
      setResult(res)
      const st = await getStats()
      setStats(st)
    } catch (e) {
      setError(e.message)
    }
    setRunning(false)
    refreshLogs()
  }

  const handleVerify = async () => {
    setVerifying(true)
    setVerifyError('')
    setVerifyResult(null)
    try {
      const res = await runVerification()
      setVerifyResult(res)
    } catch (e) {
      setVerifyError(e.message)
    }
    setVerifying(false)
    refreshLogs()
  }

  const handleCrossValidate = async () => {
    setValidating(true)
    setCvError('')
    setCvResult(null)
    try {
      const res = await runCrossValidation()
      setCvResult(res)
    } catch (e) {
      setCvError(e.message)
    }
    setValidating(false)
    refreshLogs()
  }

  const handleRoundtrip = async () => {
    setRtRunning(true)
    setRtError('')
    setRtResult(null)
    try {
      const res = await runRoundtripTest()
      setRtResult(res)
    } catch (e) {
      setRtError(e.message)
    }
    setRtRunning(false)
    refreshLogs()
  }

  const tables = result?.tables || {}

  return (
    <div className="page">
      {/* ─── Section 1: Full Pipeline ─── */}
      <div className="page-header">
        <div>
          <h1>Data Harmonization Pipeline</h1>
          <p className="muted">Processes error files only — normalizes, inserts valid rows, then reconciles corrupted data iteratively against the DB.</p>
        </div>
        <button className="btn primary" disabled={running} onClick={handleRun}>
          {running ? 'Running...' : 'Run Pipeline'}
        </button>
      </div>

      {running && (
        <div className="pipeline-running">
          <div className="spinner" />
          <p>Processing all source files through the pipeline...</p>
        </div>
      )}

      {error && <div className="banner err-banner">{error}</div>}

      {result && (
        <>
          <div className="pipeline-summary">
            <div className="summary-card">
              <span className="summary-val">{result.iterations}</span>
              <span className="summary-label">Iterations</span>
            </div>
            <div className="summary-card">
              <span className="summary-val">
                {Object.values(tables).reduce((s, t) => s + (t.error_rows_total || 0), 0).toLocaleString()}
              </span>
              <span className="summary-label">Total Error Rows</span>
            </div>
            <div className="summary-card">
              <span className="summary-val">
                {Object.values(tables).reduce((s, t) => s + (t.total_in_db || 0), 0).toLocaleString()}
              </span>
              <span className="summary-label">Inserted into DB</span>
            </div>
            <div className="summary-card warn">
              <span className="summary-val">
                {Object.values(tables).reduce((s, t) => s + (t.corrupted_remaining || 0), 0).toLocaleString()}
              </span>
              <span className="summary-label">Unrecoverable</span>
            </div>
          </div>

          <div className="table-results">
            {Object.entries(tables).map(([tableName, data]) => (
              <div key={tableName} className="result-card">
                <div
                  className="result-header"
                  onClick={() => setExpanded(expanded === tableName ? null : tableName)}
                >
                  <div className="result-title">
                    <h3>{TABLE_LABELS[tableName] || tableName}</h3>
                    <span className="result-total">{(data.total_in_db || 0).toLocaleString()} rows</span>
                  </div>
                  <div className="result-badges">
                    <span className="badge ok">{(data.total_in_db || 0).toLocaleString()} inserted</span>
                    <span className="badge warn">{(data.corrupted_remaining || 0).toLocaleString()} corrupted</span>
                  </div>
                  <span className="chevron">{expanded === tableName ? '▲' : '▼'}</span>
                </div>

                {expanded === tableName && (
                  <div className="result-detail">
                    <div className="file-list">
                      {(ERROR_FILES[tableName] || []).map(f => (
                        <div key={f} className="file-tag error-tag">{f}</div>
                      ))}
                    </div>
                    <div className="detail-stats">
                      <div><strong>Error rows processed:</strong> {(data.error_rows_total || 0).toLocaleString()}</div>
                      <div><strong>Inserted into DB:</strong> {(data.total_in_db || 0).toLocaleString()}</div>
                      <div><strong>Unrecoverable:</strong> {(data.corrupted_remaining || 0).toLocaleString()}</div>
                    </div>

                    {stats?.[tableName]?.sample?.length > 0 && (
                      <div className="detail-section">
                        <h4>DB Sample</h4>
                        <div className="tbl-wrap">
                          <table className="tbl compact">
                            <thead>
                              <tr>
                                {Object.keys(stats[tableName].sample[0]).map(k => (
                                  <th key={k}>{k}</th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {stats[tableName].sample.map((row, i) => (
                                <tr key={i}>
                                  {Object.values(row).map((v, j) => (
                                    <td key={j}>{v || ''}</td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}

                    {data.corrupted_sample?.length > 0 && (
                      <div className="detail-section">
                        <h4>Corrupted Data Sample ({data.corrupted_remaining} rows)</h4>
                        <div className="tbl-wrap">
                          <table className="tbl compact corrupted">
                            <thead>
                              <tr>
                                {Object.keys(data.corrupted_sample[0]).map(k => (
                                  <th key={k}>{k}</th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {data.corrupted_sample.slice(0, 20).map((row, i) => (
                                <tr key={i}>
                                  {Object.values(row).map((v, j) => (
                                    <td key={j}>{v ?? ''}</td>
                                  ))}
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
            ))}
          </div>
        </>
      )}

      {/* ─── Section 2: Verification ─── */}
      <div className="section-divider" />
      <div className="page-header">
        <div>
          <h1>Pipeline Verification</h1>
          <p className="muted">Runs the pipeline on clean files only, then compares every DB cell against the source file to verify correctness.</p>
        </div>
        <button className="btn secondary" disabled={verifying} onClick={handleVerify}>
          {verifying ? 'Verifying...' : 'Run Verification'}
        </button>
      </div>

      {verifying && (
        <div className="pipeline-running">
          <div className="spinner" />
          <p>Processing clean files and comparing against source...</p>
        </div>
      )}

      {verifyError && <div className="banner err-banner">{verifyError}</div>}

      {verifyResult && (
        <div className="table-results">
          {verifyResult.map((t) => {
            const isExpanded = verifyExpanded === t.table
            const accClass = t.overall_accuracy >= 99 ? 'high' : t.overall_accuracy >= 90 ? 'med' : 'low'
            return (
              <div key={t.table} className="result-card">
                <div
                  className="result-header"
                  onClick={() => setVerifyExpanded(isExpanded ? null : t.table)}
                >
                  <div className="result-title">
                    <h3>{t.label}</h3>
                    <span className="result-total">{t.db_rows ?? 0} rows in DB</span>
                  </div>
                  <div className="result-badges">
                    <span className={`accuracy-badge ${accClass}`}>{t.overall_accuracy}%</span>
                    <span className="badge ok">{t.correct_cells} correct</span>
                    {t.wrong_cells > 0 && <span className="badge failed">{t.wrong_cells} wrong</span>}
                  </div>
                  <span className="chevron">{isExpanded ? '▲' : '▼'}</span>
                </div>

                {isExpanded && (
                  <div className="result-detail">
                    <div className="file-list">
                      <div className="file-tag clean-tag">Source: {t.file}</div>
                    </div>
                    <div className="detail-stats">
                      <div><strong>Source rows:</strong> {t.source_rows}</div>
                      <div><strong>DB rows:</strong> {t.db_rows}</div>
                      <div><strong>Matched keys:</strong> {t.matched_keys}</div>
                      <div><strong>Missing from DB:</strong> {t.missing_from_db}</div>
                    </div>

                    {/* Accuracy bar */}
                    <div className="accuracy-bar-wrap">
                      <div className="accuracy-bar">
                        <div className="accuracy-fill ok" style={{ width: `${t.overall_accuracy}%` }} />
                        {t.wrong_cells > 0 && (
                          <div className="accuracy-fill bad" style={{ width: `${100 - t.overall_accuracy}%` }} />
                        )}
                      </div>
                      <span className="accuracy-text">{t.correct_cells} / {t.total_cells} cells correct</span>
                    </div>

                    {/* Per-field breakdown */}
                    <div className="detail-section">
                      <h4>Per-Field Accuracy</h4>
                      <div className="tbl-wrap">
                        <table className="tbl compact">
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
                                <td className={f.wrong > 0 ? 'warn' : ''}>{f.wrong}</td>
                                <td>
                                  <div className="mini-bar-wrap">
                                    <div className="mini-bar" style={{
                                      width: `${f.accuracy}%`,
                                      background: f.accuracy >= 99 ? 'var(--green)' : f.accuracy >= 90 ? 'var(--yellow)' : 'var(--red)',
                                    }} />
                                    <span>{f.accuracy}%</span>
                                  </div>
                                </td>
                                <td className="mismatches">
                                  {f.mismatches?.slice(0, 2).map((m, i) => (
                                    <div key={i} className="mismatch">
                                      key={m.key}: <span className="expected">{m.expected || '∅'}</span> → <span className="got">{m.got || '∅'}</span>
                                    </div>
                                  ))}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>

                    {/* Mismatch sample */}
                    {t.mismatch_sample?.length > 0 && (
                      <div className="detail-section">
                        <h4>Mismatch Details ({t.wrong_cells} total)</h4>
                        <div className="tbl-wrap">
                          <table className="tbl compact">
                            <thead>
                              <tr><th>Key</th><th>Field</th><th>Expected</th><th>Got</th></tr>
                            </thead>
                            <tbody>
                              {t.mismatch_sample.slice(0, 20).map((m, i) => (
                                <tr key={i}>
                                  <td>{m.key}</td>
                                  <td><code>{m.field}</code></td>
                                  <td className="cell-expected">{m.expected || '∅'}</td>
                                  <td className="cell-got">{m.got || '∅'}</td>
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

      {/* ─── Section 3: Cross-Validation ─── */}
      <div className="section-divider" />
      <div className="page-header">
        <div>
          <h1>Cross-Validation</h1>
          <p className="muted">Validates the error-pipeline DB via ground-truth comparison, cross-table joins, referential integrity, duplicate detection, and medical sanity checks.</p>
        </div>
        <button className="btn secondary" disabled={validating} onClick={handleCrossValidate}>
          {validating ? 'Validating...' : 'Run Cross-Validation'}
        </button>
      </div>

      {validating && (
        <div className="pipeline-running">
          <div className="spinner" />
          <p>Running cross-validation checks against the DB...</p>
        </div>
      )}

      {cvError && <div className="banner err-banner">{cvError}</div>}

      {cvResult && (
        <>
          {/* Summary score */}
          <div className="pipeline-summary">
            <div className={`summary-card ${cvResult.summary.score >= 90 ? '' : 'warn'}`}>
              <span className="summary-val">{cvResult.summary.score}%</span>
              <span className="summary-label">Overall Score</span>
            </div>
            <div className="summary-card">
              <span className="summary-val">{cvResult.summary.passed}</span>
              <span className="summary-label">Checks Passed</span>
            </div>
            <div className={`summary-card ${cvResult.summary.failed > 0 ? 'warn' : ''}`}>
              <span className="summary-val">{cvResult.summary.failed}</span>
              <span className="summary-label">Checks Failed</span>
            </div>
            <div className="summary-card">
              <span className="summary-val">{cvResult.summary.total_checks}</span>
              <span className="summary-label">Total Checks</span>
            </div>
          </div>

          {/* Sections */}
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
              <div key={section.key} className="result-card">
                <div
                  className="result-header"
                  onClick={() => setCvExpanded(isOpen ? null : section.key)}
                >
                  <div className="result-title">
                    <h3>{section.title}</h3>
                    <span className="result-total">{checks.length} checks</span>
                  </div>
                  <div className="result-badges">
                    <span className={`badge ${allPassed ? 'ok' : 'failed'}`}>
                      {allPassed ? 'ALL PASSED' : `${checks.filter(c => !c.passed).length} FAILED`}
                    </span>
                  </div>
                  <span className="chevron">{isOpen ? '▲' : '▼'}</span>
                </div>

                {isOpen && (
                  <div className="result-detail">
                    {checks.map((check, i) => (
                      <div key={i} className={`cv-check ${check.passed ? 'cv-pass' : 'cv-fail'}`}>
                        <div className="cv-check-header">
                          <span className={`cv-indicator ${check.passed ? 'pass' : 'fail'}`}>
                            {check.passed ? 'PASS' : 'FAIL'}
                          </span>
                          <span className="cv-check-name">{check.name}</span>
                        </div>
                        <div className="cv-check-details">
                          {/* Render all numeric/string properties as key-value pairs */}
                          {Object.entries(check)
                            .filter(([k, v]) => !['name', 'passed', 'mismatches', 'conflict_samples',
                              'contradiction_samples', 'samples', 'outlier_samples', 'invalid_samples'].includes(k)
                              && (typeof v === 'number' || typeof v === 'string'))
                            .map(([k, v]) => (
                              <span key={k} className="cv-stat">
                                <strong>{k.replace(/_/g, ' ')}:</strong> {typeof v === 'number' && v > 999 ? v.toLocaleString() : v}
                              </span>
                            ))}
                        </div>

                        {/* Show mismatches / samples if present */}
                        {(check.mismatches?.length > 0 || check.conflict_samples?.length > 0 ||
                          check.contradiction_samples?.length > 0 || check.samples?.length > 0 ||
                          check.outlier_samples?.length > 0 || check.invalid_samples?.length > 0) && (
                          <div className="cv-samples">
                            {(check.mismatches || check.conflict_samples || check.contradiction_samples ||
                              check.samples || check.outlier_samples || check.invalid_samples || [])
                              .slice(0, 5)
                              .map((s, j) => (
                                <div key={j} className="cv-sample-row">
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
        </>
      )}

      {/* ─── Section 4: Round-Trip Test ─── */}
      <div className="section-divider" />
      <div className="page-header">
        <div>
          <h1>Round-Trip Proof</h1>
          <p className="muted">Generates a clean dataset, corrupts it with real error patterns (duplicates, special chars, format changes, wrong IDs), runs the pipeline, and verifies every recovered row matches the original.</p>
        </div>
        <button className="btn primary" disabled={rtRunning} onClick={handleRoundtrip}>
          {rtRunning ? 'Testing...' : 'Run Round-Trip Test'}
        </button>
      </div>

      {rtRunning && (
        <div className="pipeline-running">
          <div className="spinner" />
          <p>Generating clean data, corrupting it, running pipeline, comparing...</p>
        </div>
      )}

      {rtError && <div className="banner err-banner">{rtError}</div>}

      {rtResult && (
        <>
          {/* Summary */}
          <div className="pipeline-summary">
            <div className={`summary-card ${rtResult.summary.all_passed ? '' : 'warn'}`}>
              <span className="summary-val">{rtResult.summary.overall_accuracy}%</span>
              <span className="summary-label">Cell Accuracy</span>
            </div>
            <div className="summary-card">
              <span className="summary-val">{rtResult.summary.tables_passed}/{rtResult.summary.tables_total}</span>
              <span className="summary-label">Tables Passed</span>
            </div>
            <div className="summary-card">
              <span className="summary-val">{rtResult.summary.total_cells_compared.toLocaleString()}</span>
              <span className="summary-label">Cells Compared</span>
            </div>
            <div className={`summary-card ${rtResult.summary.total_phantom_keys > 0 ? 'warn' : ''}`}>
              <span className="summary-val">{rtResult.summary.total_phantom_keys}</span>
              <span className="summary-label">Phantom Keys</span>
            </div>
          </div>

          <div className="rt-info">
            <span>Pipeline converged in <strong>{rtResult.iterations}</strong> iterations</span>
          </div>

          {/* Per-table results */}
          <div className="table-results">
            {Object.entries(rtResult.tables).map(([key, t]) => {
              const isOpen = rtExpanded === key
              return (
                <div key={key} className="result-card">
                  <div className="result-header" onClick={() => setRtExpanded(isOpen ? null : key)}>
                    <div className="result-title">
                      <h3>{t.label}</h3>
                      <span className="result-total">
                        {t.clean_rows} clean → {t.corrupted_rows} corrupted → {t.db_rows} recovered
                      </span>
                    </div>
                    <div className="result-badges">
                      <span className={`accuracy-badge ${t.cell_accuracy >= 99 ? 'high' : t.cell_accuracy >= 90 ? 'med' : 'low'}`}>
                        {t.cell_accuracy}%
                      </span>
                      <span className={`badge ${t.phantom_keys === 0 ? 'ok' : 'failed'}`}>
                        {t.phantom_keys === 0 ? 'No phantoms' : `${t.phantom_keys} phantom keys`}
                      </span>
                      <span className={`badge ${t.passed ? 'ok' : 'failed'}`}>
                        {t.passed ? 'PASSED' : 'FAILED'}
                      </span>
                    </div>
                    <span className="chevron">{isOpen ? '▲' : '▼'}</span>
                  </div>

                  {isOpen && (
                    <div className="result-detail">
                      <div className="detail-stats">
                        <div><strong>Clean rows:</strong> {t.clean_rows}</div>
                        <div><strong>Corrupted rows:</strong> {t.corrupted_rows}</div>
                        <div><strong>DB rows:</strong> {t.db_rows}</div>
                        <div><strong>Clean keys:</strong> {t.clean_keys}</div>
                        <div><strong>DB keys:</strong> {t.db_keys}</div>
                        <div><strong>Overlap keys:</strong> {t.overlap_keys}</div>
                        <div><strong>Recovery rate:</strong> {t.recovery_rate}%</div>
                        <div><strong>Phantom keys (not in clean):</strong> {t.phantom_keys}</div>
                      </div>

                      {/* Accuracy bar */}
                      <div className="accuracy-bar-wrap">
                        <div className="accuracy-bar">
                          <div className="accuracy-fill ok" style={{ width: `${t.cell_accuracy}%` }} />
                          {t.wrong_cells > 0 && (
                            <div className="accuracy-fill bad" style={{ width: `${100 - t.cell_accuracy}%` }} />
                          )}
                        </div>
                        <span className="accuracy-text">
                          {t.matching_cells.toLocaleString()} / {t.total_cells.toLocaleString()} cells match original
                        </span>
                      </div>

                      {t.phantom_samples?.length > 0 && (
                        <div className="cv-samples">
                          <strong>Phantom key samples:</strong> {t.phantom_samples.join(', ')}
                        </div>
                      )}

                      {t.mismatches?.length > 0 && (
                        <div className="detail-section">
                          <h4>Mismatches ({t.wrong_cells} cells)</h4>
                          <div className="tbl-wrap">
                            <table className="tbl compact">
                              <thead>
                                <tr><th>Key</th><th>Field</th><th>Original</th><th>DB</th></tr>
                              </thead>
                              <tbody>
                                {t.mismatches.map((m, i) => (
                                  <tr key={i}>
                                    <td>{m.key}</td>
                                    <td><code>{m.field}</code></td>
                                    <td className="cell-expected">{m.clean || '∅'}</td>
                                    <td className="cell-got">{m.db || '∅'}</td>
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
