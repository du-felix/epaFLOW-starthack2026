import { useState } from 'react'
import { runValidation } from '../api'

const TABLE_LABELS = {
  import_labs_data: 'Lab Results',
  import_icd10_data: 'ICD-10 / OPS',
  import_device_motion_data: 'Device Motion (Hourly)',
  import_device_1hz_motion_data: 'Device Motion (1Hz)',
  import_medication_inpatient_data: 'Medications',
  import_nursing_daily_reports_data: 'Nursing Reports',
  import_ac_data: 'epaAC Assessments',
}

export default function Validation() {
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [expandedTest, setExpandedTest] = useState(null)

  const handleRun = async () => {
    setRunning(true)
    setError('')
    setResult(null)
    try {
      const res = await runValidation()
      setResult(res)
    } catch (e) {
      setError(e.message)
    }
    setRunning(false)
  }

  const s = result?.summary

  return (
    <div className="page">
      <div className="page-top">
        <h1 className="page-title">Pipeline Validation</h1>
        <p className="page-subtitle">
          Run ohneFehler test files through the mapping pipeline and verify detection, mapping, and clean rate
        </p>
      </div>

      <div className="val-controls">
        <button className="btn primary" onClick={handleRun} disabled={running}>
          {running ? 'Running validation...' : 'Run Validation Tests'}
        </button>
        {running && <LoadingBar />}
      </div>

      {error && <div className="banner err">{error}</div>}

      {s && (
        <>
          <div className="val-summary">
            <div className={`val-summary-card ${s.avg_clean_pct >= 90 ? 'green' : s.avg_clean_pct >= 70 ? 'orange' : 'red'}`}>
              <span className="val-summary-big">{s.avg_clean_pct}%</span>
              <span className="val-summary-label">Avg Clean Rate</span>
            </div>
            <div className="val-summary-card">
              <span className="val-summary-big">{s.avg_field_coverage}%</span>
              <span className="val-summary-label">Avg Field Coverage</span>
            </div>
            <div className="val-summary-card">
              <span className="val-summary-big">{s.table_detection_correct}/{s.ok}</span>
              <span className="val-summary-label">Table Detection Correct</span>
            </div>
            <div className="val-summary-card green">
              <span className="val-summary-big">{s.ok}/{s.total}</span>
              <span className="val-summary-label">Tests OK</span>
            </div>
            {s.errors > 0 && (
              <div className="val-summary-card red">
                <span className="val-summary-big">{s.errors}</span>
                <span className="val-summary-label">Errors</span>
              </div>
            )}
            {s.skipped > 0 && (
              <div className="val-summary-card">
                <span className="val-summary-big">{s.skipped}</span>
                <span className="val-summary-label">Skipped</span>
              </div>
            )}
          </div>

          <div className="val-results">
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
                {result.tests.map((t, i) => {
                  const isExpanded = expandedTest === i
                  return (
                    <PipelineRow key={i} t={t} isExpanded={isExpanded}
                      onToggle={() => setExpandedTest(isExpanded ? null : i)} />
                  )
                })}
              </tbody>
            </table>
          </div>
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
                {t.had_no_headers && <span className="val-badge orange">No headers detected</span>}
              </div>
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
      <span>Processing test files through the mapping pipeline...</span>
    </div>
  )
}
