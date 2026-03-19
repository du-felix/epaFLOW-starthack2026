import { useState, useEffect } from 'react'
import { getLlmStatus, runNursingAnalysis, runAnomalyDetection } from '../api'

export default function LlmInsights() {
  const [llmStatus, setLlmStatus] = useState(null)
  const [nursingData, setNursingData] = useState(null)
  const [anomalyData, setAnomalyData] = useState(null)
  const [nursingLoading, setNursingLoading] = useState(false)
  const [anomalyLoading, setAnomalyLoading] = useState(false)
  const [error, setError] = useState(null)
  const [expandedNursing, setExpandedNursing] = useState({})
  const [expandedAnomaly, setExpandedAnomaly] = useState({})

  useEffect(() => {
    getLlmStatus().then(setLlmStatus).catch(() => setLlmStatus({ available: false }))
  }, [])

  const handleNursing = async () => {
    setNursingLoading(true)
    setError(null)
    try {
      const data = await runNursingAnalysis({ limit: 20 })
      setNursingData(data)
    } catch (e) {
      setError(e.message)
    }
    setNursingLoading(false)
  }

  const handleAnomalies = async () => {
    setAnomalyLoading(true)
    setError(null)
    try {
      const data = await runAnomalyDetection({ limit: 10 })
      setAnomalyData(data)
    } catch (e) {
      setError(e.message)
    }
    setAnomalyLoading(false)
  }

  const toggleNursing = (id) => {
    setExpandedNursing(prev => ({ ...prev, [id]: !prev[id] }))
  }
  const toggleAnomaly = (id) => {
    setExpandedAnomaly(prev => ({ ...prev, [id]: !prev[id] }))
  }

  const severityColor = (s) => ({
    low: '#3b82f6',
    medium: '#f59e0b',
    high: '#ef4444',
    critical: '#dc2626',
  }[s] || '#6b7280')

  return (
    <div className="page">
      <div className="page-top">
        <h1 className="page-title">LLM Insights</h1>
        <p className="page-subtitle">Local AI-powered analysis using DeepSeek R1</p>
      </div>

      {/* LLM Status */}
      <div className="section">
        <div className="section-header">
          <h2>Model Status</h2>
        </div>
        <div className="llm-status-card">
          <span className={`status-dot ${llmStatus?.available ? 'green' : 'red'}`} />
          <span className="llm-status-text">
            {llmStatus?.available
              ? `Connected — ${llmStatus.model}`
              : 'Ollama not available — start with: ollama serve'}
          </span>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {/* Nursing Text Analysis */}
      <div className="section">
        <div className="section-header">
          <h2>Nursing Note Analysis</h2>
          <button
            className="btn btn-primary"
            onClick={handleNursing}
            disabled={nursingLoading || !llmStatus?.available}
          >
            {nursingLoading ? 'Analyzing...' : 'Extract Structured Data'}
          </button>
        </div>
        <p className="section-desc">
          Extracts pain scores, mobility status, vital signs, interventions, and more from free-text nursing notes.
        </p>

        {nursingLoading && (
          <div className="llm-progress">
            <div className="llm-spinner" />
            <span>Processing nursing notes with local LLM... This may take a minute.</span>
          </div>
        )}

        {nursingData && !nursingLoading && (
          <div className="llm-results">
            <div className="llm-summary-row">
              <div className="llm-stat">
                <span className="llm-stat-value">{nursingData.total_processed}</span>
                <span className="llm-stat-label">Notes Processed</span>
              </div>
              <div className="llm-stat">
                <span className="llm-stat-value">{nursingData.total_extracted}</span>
                <span className="llm-stat-label">With Extracted Data</span>
              </div>
              <div className="llm-stat">
                <span className="llm-stat-value">
                  {nursingData.total_processed > 0
                    ? Math.round((nursingData.total_extracted / nursingData.total_processed) * 100)
                    : 0}%
                </span>
                <span className="llm-stat-label">Extraction Rate</span>
              </div>
            </div>

            {nursingData.results.map((r) => (
              <div key={r.id} className="llm-card">
                <div className="llm-card-header" onClick={() => toggleNursing(r.id)}>
                  <div className="llm-card-title">
                    <span className="llm-card-badge">Case {r.case_id}</span>
                    <span className="llm-card-meta">{r.ward} &middot; {r.shift} &middot; {r.report_date}</span>
                  </div>
                  <span className="llm-toggle">{expandedNursing[r.id] ? '−' : '+'}</span>
                </div>
                {expandedNursing[r.id] && (
                  <div className="llm-card-body">
                    <div className="llm-note-preview">{r.note_preview}...</div>
                    <div className="llm-extracted-grid">
                      {r.extracted.pain_score != null && (
                        <div className="llm-field">
                          <span className="llm-field-label">Pain Score</span>
                          <span className="llm-field-value">{r.extracted.pain_score}/10</span>
                        </div>
                      )}
                      {r.extracted.mobility_status && (
                        <div className="llm-field">
                          <span className="llm-field-label">Mobility</span>
                          <span className="llm-field-value">{r.extracted.mobility_status}</span>
                        </div>
                      )}
                      {r.extracted.consciousness && (
                        <div className="llm-field">
                          <span className="llm-field-label">Consciousness</span>
                          <span className="llm-field-value">{r.extracted.consciousness}</span>
                        </div>
                      )}
                      {r.extracted.fall_risk && (
                        <div className="llm-field">
                          <span className="llm-field-label">Fall Risk</span>
                          <span className="llm-field-value">{r.extracted.fall_risk}</span>
                        </div>
                      )}
                      {r.extracted.nutrition_status && (
                        <div className="llm-field">
                          <span className="llm-field-label">Nutrition</span>
                          <span className="llm-field-value">{r.extracted.nutrition_status}</span>
                        </div>
                      )}
                      {r.extracted.wound_status && (
                        <div className="llm-field">
                          <span className="llm-field-label">Wound</span>
                          <span className="llm-field-value">{r.extracted.wound_status}</span>
                        </div>
                      )}
                      {r.extracted.vital_signs && (
                        <div className="llm-field llm-field-wide">
                          <span className="llm-field-label">Vital Signs</span>
                          <span className="llm-field-value">
                            {Object.entries(r.extracted.vital_signs).map(([k, v]) => (
                              <span key={k} className="llm-vital">{k}: {v}</span>
                            ))}
                          </span>
                        </div>
                      )}
                      {r.extracted.interventions?.length > 0 && (
                        <div className="llm-field llm-field-wide">
                          <span className="llm-field-label">Interventions</span>
                          <ul className="llm-intervention-list">
                            {r.extracted.interventions.map((iv, i) => <li key={i}>{iv}</li>)}
                          </ul>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Anomaly Detection */}
      <div className="section">
        <div className="section-header">
          <h2>Medical Anomaly Detection</h2>
          <button
            className="btn btn-primary"
            onClick={handleAnomalies}
            disabled={anomalyLoading || !llmStatus?.available}
          >
            {anomalyLoading ? 'Analyzing...' : 'Detect Anomalies'}
          </button>
        </div>
        <p className="section-desc">
          Cross-references patient demographics, diagnoses, and lab values to find contextually implausible data.
        </p>

        {anomalyLoading && (
          <div className="llm-progress">
            <div className="llm-spinner" />
            <span>Running anomaly detection with local LLM... This may take a minute.</span>
          </div>
        )}

        {anomalyData && !anomalyLoading && (
          <div className="llm-results">
            <div className="llm-summary-row">
              <div className="llm-stat">
                <span className="llm-stat-value">{anomalyData.patients_analyzed}</span>
                <span className="llm-stat-label">Patients Analyzed</span>
              </div>
              <div className="llm-stat">
                <span className="llm-stat-value">{anomalyData.patients_with_anomalies}</span>
                <span className="llm-stat-label">With Anomalies</span>
              </div>
              <div className="llm-stat">
                <span className="llm-stat-value">
                  {anomalyData.results.reduce((sum, r) => sum + r.anomalies.length, 0)}
                </span>
                <span className="llm-stat-label">Total Findings</span>
              </div>
            </div>

            {anomalyData.results.map((r) => (
              <div key={r.case_id} className="llm-card">
                <div className="llm-card-header" onClick={() => toggleAnomaly(r.case_id)}>
                  <div className="llm-card-title">
                    <span className="llm-card-badge">Case {r.case_id}</span>
                    <span className="llm-card-meta">
                      {r.patient_context.age && `Age ${r.patient_context.age}`}
                      {r.patient_context.gender && ` · ${r.patient_context.gender}`}
                      {` · ${r.anomalies.length} finding${r.anomalies.length !== 1 ? 's' : ''}`}
                    </span>
                  </div>
                  <span className="llm-toggle">{expandedAnomaly[r.case_id] ? '−' : '+'}</span>
                </div>
                {expandedAnomaly[r.case_id] && (
                  <div className="llm-card-body">
                    {r.anomalies.map((a, i) => (
                      <div key={i} className="llm-anomaly-item">
                        <div className="llm-anomaly-header">
                          <span
                            className="llm-severity-badge"
                            style={{ backgroundColor: severityColor(a.severity) }}
                          >
                            {a.severity}
                          </span>
                          <span className="llm-anomaly-field">{a.field}</span>
                          {a.value != null && (
                            <span className="llm-anomaly-value">= {String(a.value)}</span>
                          )}
                        </div>
                        <p className="llm-anomaly-reason">{a.reason}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}

            {anomalyData.results.length === 0 && (
              <div className="llm-empty">No anomalies detected across analyzed patients.</div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
