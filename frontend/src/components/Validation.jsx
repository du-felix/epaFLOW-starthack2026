import { useState, useRef } from 'react'
import { runValidation } from '../api'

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

export default function Validation({ onRunningChange }) {
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [expandedPipeline, setExpandedPipeline] = useState(null)
  const [expandedCheck, setExpandedCheck] = useState(null)
  const abortRef = useRef(null)

  const handleRun = async () => {
    const controller = new AbortController()
    abortRef.current = controller
    setRunning(true)
    setError('')
    setResult(null)
    onRunningChange?.(true)
    try {
      const res = await runValidation(controller.signal)
      setResult(res)
    } catch (e) {
      if (e.name !== 'AbortError') setError(e.message)
    }
    abortRef.current = null
    setRunning(false)
    onRunningChange?.(false)
  }

  const handleCancel = () => abortRef.current?.abort()

  const ps = result?.pipeline_summary
  const cd = result?.checkdata
  const cs = cd?.summary

  return (
    <div className="page">
      <div className="page-top">
        <h1 className="page-title">Pipeline Validation</h1>
        <p className="page-subtitle">
          Run ohneFehler files through the pipeline, and compare Checkdata output against the .bak backup
        </p>
      </div>

      <div className="val-controls">
        <button className="btn primary" onClick={handleRun} disabled={running}>
          {running ? 'Running validation...' : 'Run Validation Tests'}
        </button>
        {running && (
          <button className="btn outline small ip-cancel-btn" onClick={handleCancel}>Cancel</button>
        )}
        {running && <LoadingBar />}
      </div>

      {error && <div className="banner err">{error}</div>}

      {result && (
        <>
          {/* ── Summary cards ── */}
          <div className="val-summary">
            {ps && (
              <div className={`val-summary-card ${ps.avg_clean_pct >= 90 ? 'green' : ps.avg_clean_pct >= 70 ? 'orange' : 'red'}`}>
                <span className="val-summary-big">{ps.avg_clean_pct}%</span>
                <span className="val-summary-label">Pipeline Clean Rate</span>
              </div>
            )}
            {cs && cs.overall_accuracy != null && (
              <div className={`val-summary-card ${cs.overall_accuracy >= 95 ? 'green' : cs.overall_accuracy >= 80 ? 'orange' : 'red'}`}>
                <span className="val-summary-big">{cs.overall_accuracy}%</span>
                <span className="val-summary-label">Checkdata vs .bak</span>
              </div>
            )}
            {ps && (
              <div className="val-summary-card">
                <span className="val-summary-big">{ps.table_detection_correct}/{ps.ok}</span>
                <span className="val-summary-label">Table Detection</span>
              </div>
            )}
            {ps && (
              <div className="val-summary-card">
                <span className="val-summary-big">{ps.avg_field_coverage}%</span>
                <span className="val-summary-label">Field Coverage</span>
              </div>
            )}
            {cs && (
              <div className="val-summary-card">
                <span className="val-summary-big">{cs.total_comparisons?.toLocaleString()}</span>
                <span className="val-summary-label">Field Comparisons</span>
              </div>
            )}
            {((ps?.errors || 0) + (cd?.file_results?.filter(f => f.status === 'error').length || 0)) > 0 && (
              <div className="val-summary-card red">
                <span className="val-summary-big">{(ps?.errors || 0) + (cd?.file_results?.filter(f => f.status === 'error').length || 0)}</span>
                <span className="val-summary-label">Errors</span>
              </div>
            )}
          </div>

          {/* ── Pipeline tests ── */}
          {result.pipeline_tests?.length > 0 && (
            <div className="val-results">
              <h3 className="val-section-title">Pipeline Tests (ohneFehler)</h3>
              <table className="val-table">
                <thead>
                  <tr>
                    <th>Status</th>
                    <th>File</th>
                    <th>Table</th>
                    <th>Detection</th>
                    <th>Method</th>
                    <th>Mapped</th>
                    <th>Coverage</th>
                    <th>Rows</th>
                    <th>Clean</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {result.pipeline_tests.map((t, i) => (
                    <PipelineRow key={i} t={t} isExpanded={expandedPipeline === i}
                      onToggle={() => setExpandedPipeline(expandedPipeline === i ? null : i)} />
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* ── Checkdata vs .bak ── */}
          {cd?.status === 'ok' && cd.table_comparisons?.length > 0 && (
            <div className="val-results">
              <h3 className="val-section-title">Checkdata vs .bak Comparison</h3>
              <table className="val-table">
                <thead>
                  <tr>
                    <th>Status</th>
                    <th>Table</th>
                    <th>Pipeline Rows</th>
                    <th>.bak Rows</th>
                    <th>Matched</th>
                    <th>Comparisons</th>
                    <th>Accuracy</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {cd.table_comparisons.map((t, i) => (
                    <CheckdataRow key={i} t={t} isExpanded={expandedCheck === i}
                      onToggle={() => setExpandedCheck(expandedCheck === i ? null : i)} />
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {cd?.status === 'error' && (
            <div className="banner err">Checkdata comparison error: {cd.detail}</div>
          )}
        </>
      )}
    </div>
  )
}

function PipelineRow({ t, isExpanded, onToggle }) {
  return (
    <>
      <tr className={`val-row ${t.status}`} onClick={onToggle}>
        <td>
          {t.status === 'ok' && t.clean_pct >= 90 && <span className="val-badge green">PASS</span>}
          {t.status === 'ok' && t.clean_pct < 90 && <span className="val-badge orange">WARN</span>}
          {t.status === 'error' && <span className="val-badge red">ERR</span>}
          {t.status === 'skip' && <span className="val-badge grey">SKIP</span>}
        </td>
        <td className="val-file">{t.file}</td>
        <td>{TABLE_LABELS[t.table] || t.table}</td>
        <td>
          {t.table_correct != null && (
            <span className={`val-badge small ${t.table_correct ? 'green' : 'red'}`}>
              {t.table_correct ? 'OK' : 'WRONG'}
            </span>
          )}
        </td>
        <td>{t.mapping_method || '—'}</td>
        <td>{t.columns_mapped != null ? `${t.columns_mapped}/${t.columns_total}` : '—'}</td>
        <td>{t.field_coverage != null ? `${t.field_coverage}%` : '—'}</td>
        <td>{t.total_rows?.toLocaleString() || '—'}</td>
        <td>
          {t.status === 'ok' ? (
            <span className={`val-accuracy ${t.clean_pct >= 90 ? 'green' : t.clean_pct >= 70 ? 'orange' : 'red'}`}>
              {t.clean_pct}%
            </span>
          ) : (
            <span className="val-detail-text">{t.detail}</span>
          )}
        </td>
        <td>
          {t.status === 'ok' && (
            <button className="btn small outline val-expand-btn">
              {isExpanded ? '▲' : '▼'}
            </button>
          )}
        </td>
      </tr>
      {isExpanded && t.status === 'ok' && (
        <tr className="val-detail-row">
          <td colSpan="10">
            <div className="val-detail-panel">
              <div className="val-detail-stats">
                <span>Clean rows: {t.clean_rows}/{t.total_rows}</span>
                <span>Key populated: {t.key_populated}/{t.total_rows}</span>
                <span>Source coverage: {t.source_coverage}%</span>
                <span>Avg confidence: {t.avg_confidence}</span>
                {t.had_no_headers && <span className="val-badge orange">No headers</span>}
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

function CheckdataRow({ t, isExpanded, onToggle }) {
  const accClass = t.accuracy >= 95 ? 'green' : t.accuracy >= 80 ? 'orange' : 'red'
  return (
    <>
      <tr className={`val-row ok`} onClick={onToggle}>
        <td>
          {t.accuracy >= 95 && <span className="val-badge green">PASS</span>}
          {t.accuracy < 95 && t.accuracy >= 80 && <span className="val-badge orange">WARN</span>}
          {t.accuracy < 80 && <span className="val-badge red">FAIL</span>}
        </td>
        <td>{TABLE_LABELS[t.table] || t.table}</td>
        <td>{t.pipeline_rows}</td>
        <td>{t.bak_rows}</td>
        <td>{t.rows_matched}/{t.pipeline_rows}</td>
        <td>{t.total_comparisons?.toLocaleString()}</td>
        <td><span className={`val-accuracy ${accClass}`}>{t.accuracy}%</span></td>
        <td>
          <button className="btn small outline val-expand-btn">
            {isExpanded ? '▲' : '▼'}
          </button>
        </td>
      </tr>
      {isExpanded && (
        <tr className="val-detail-row">
          <td colSpan="8">
            <div className="val-detail-panel">
              {/* Field accuracy breakdown */}
              <h4>Field Accuracy</h4>
              <div className="val-field-grid">
                {t.field_results?.map(fr => (
                  <div key={fr.field} className={`val-field-card ${fr.accuracy >= 95 ? 'green' : fr.accuracy >= 80 ? 'orange' : 'red'}`}>
                    <div className="val-field-name">{fr.field}</div>
                    <div className="val-field-sub">{fr.sql_col}</div>
                    <div className="val-field-bar">
                      <div className="val-field-fill" style={{ width: `${fr.accuracy}%` }} />
                    </div>
                    <div className="val-field-pct">{fr.accuracy}% ({fr.matches}/{fr.total})</div>
                    {fr.sample_mismatches?.length > 0 && (
                      <div className="val-field-mismatches">
                        {fr.sample_mismatches.map((m, mi) => (
                          <div key={mi} className="val-mismatch-row">
                            <span className="val-mm-expected" title={m.pipeline}>pipe: {m.pipeline?.slice(0, 25)}</span>
                            <span className="val-mm-got" title={m.bak}>bak: {m.bak?.slice(0, 25)}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>

              {/* Sample mismatches */}
              {t.mismatches_sample?.length > 0 && (
                <>
                  <h4>Sample Mismatches ({t.total_comparisons - t.matches} total)</h4>
                  <table className="val-mismatch-table">
                    <thead>
                      <tr><th>Case</th><th>Field</th><th>SQL Col</th><th>Pipeline</th><th>.bak</th></tr>
                    </thead>
                    <tbody>
                      {t.mismatches_sample.map((m, mi) => (
                        <tr key={mi}>
                          <td>{m.case_id}</td>
                          <td>{m.field}</td>
                          <td>{m.sql_col}</td>
                          <td className="val-expected">{m.pipeline}</td>
                          <td className="val-got">{m.bak}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              )}
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

function LoadingBar() {
  return (
    <div className="val-loading">
      <div className="val-loading-bar" />
      <span>Processing test files and comparing against .bak backup...</span>
    </div>
  )
}
