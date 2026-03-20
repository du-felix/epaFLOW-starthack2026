import { useState, useEffect } from "react";
import {
  runVerification,
  runCrossValidation,
  runRoundtripTest,
  getImportLogs,
} from "../api";

const TABLE_LABELS = {
  case_data: "Case Data",
  import_ac_data: "epaAC Assessments",
  import_labs_data: "Lab Results",
  import_icd10_data: "ICD-10 / OPS",
  import_device_motion_data: "Device Motion (Hourly)",
  import_device_1hz_motion_data: "Device Motion (1Hz)",
  import_medication_inpatient_data: "Medications",
  import_nursing_daily_reports_data: "Nursing Reports",
};

const ERROR_FILES = {
  case_data: ["synth_cases.csv", "synth_cases.xlsx"],
  import_ac_data: ["synth_epaac.csv", "synth_epaac.xlsx"],
  import_labs_data: ["synth_labs.csv", "synth_labs.xlsx"],
  import_icd10_data: [
    "synth_cases_icd10_ops.csv",
    "synth_cases_icd10_ops.xlsx",
  ],
  import_device_motion_data: [
    "synth_device_motion_fall.csv",
    "synth_device_motion_fall.xlsx",
  ],
  import_device_1hz_motion_data: [
    "synth_device_raw_1hz_motion_fall.csv",
    "synth_device_raw_1hz_motion_fall.xlsx",
  ],
  import_medication_inpatient_data: [
    "synth_medication_raw_inpatient.csv",
    "synth_medication_raw_inpatient.xlsx",
  ],
  import_nursing_daily_reports_data: [
    "synth_nursing_daily_reports.csv",
    "synth_nursing_daily_reports.xlsx",
  ],
};

const TABS = [
  {
    id: "verify",
    label: "Verification",
    icon: (
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
      >
        <path d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    ),
  },
  {
    id: "cross",
    label: "Cross-Validation",
    icon: (
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
      >
        <path d="M7.5 21L3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5" />
      </svg>
    ),
  },
  {
    id: "roundtrip",
    label: "Round-Trip",
    icon: (
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
      >
        <path d="M19.5 12c0-1.232-.046-2.453-.138-3.662a4.006 4.006 0 00-3.7-3.7 48.678 48.678 0 00-7.324 0 4.006 4.006 0 00-3.7 3.7c-.017.22-.032.441-.046.662M19.5 12l3-3m-3 3l-3-3m-12 3c0 1.232.046 2.453.138 3.662a4.006 4.006 0 003.7 3.7 48.656 48.656 0 007.324 0 4.006 4.006 0 003.7-3.7c.017-.22.032-.441.046-.662M4.5 12l3 3m-3-3l-3 3" />
      </svg>
    ),
  },
];

export default function Pipeline() {
  const [activeTab, setActiveTab] = useState("verify");

  const [verifying, setVerifying] = useState(false);
  const [verifyResult, setVerifyResult] = useState(null);
  const [verifyError, setVerifyError] = useState("");
  const [verifyExpanded, setVerifyExpanded] = useState(null);

  const [validating, setValidating] = useState(false);
  const [cvResult, setCvResult] = useState(null);
  const [cvError, setCvError] = useState("");
  const [cvExpanded, setCvExpanded] = useState(null);

  const [rtRunning, setRtRunning] = useState(false);
  const [rtResult, setRtResult] = useState(null);
  const [rtError, setRtError] = useState("");
  const [rtExpanded, setRtExpanded] = useState(null);

  const [recentLogs, setRecentLogs] = useState([]);

  // Load recent logs on mount and after any run completes
  const refreshLogs = () => {
    getImportLogs()
      .then((res) => setRecentLogs(res.logs?.slice(0, 5) || []))
      .catch(() => {});
  };
  useEffect(() => {
    refreshLogs();
  }, []);

  const handleVerify = async () => {
    setVerifying(true);
    setVerifyError("");
    setVerifyResult(null);
    try {
      const res = await runVerification();
      setVerifyResult(res);
    } catch (e) {
      setVerifyError(e.message);
    }
    setVerifying(false);
    refreshLogs();
  };

  const handleCrossValidate = async () => {
    setValidating(true);
    setCvError("");
    setCvResult(null);
    try {
      const res = await runCrossValidation();
      setCvResult(res);
    } catch (e) {
      setCvError(e.message);
    }
    setValidating(false);
    refreshLogs();
  };

  const handleRoundtrip = async () => {
    setRtRunning(true);
    setRtError("");
    setRtResult(null);
    try {
      const res = await runRoundtripTest();
      setRtResult(res);
    } catch (e) {
      setRtError(e.message);
    }
    setRtRunning(false);
    refreshLogs();
  };

  return (
    <div className="page">
      <div className="page-top">
        <h1 className="page-title">Data Harmonization</h1>
        <p className="page-subtitle">
          Process, validate, and verify healthcare data quality
        </p>
      </div>

      <div className="tab-bar">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            className={`tab ${activeTab === tab.id ? "active" : ""}`}
            onClick={() => setActiveTab(tab.id)}
          >
            <span className="tab-icon">{tab.icon}</span>
            <span>{tab.label}</span>
            {tab.id === "verify" && verifyResult && (
              <span className="tab-dot done" />
            )}
            {tab.id === "cross" && cvResult && (
              <span className="tab-dot done" />
            )}
            {tab.id === "roundtrip" && rtResult && (
              <span className="tab-dot done" />
            )}
          </button>
        ))}
      </div>

      {/* ─── Tab: Verification ─── */}
      {activeTab === "verify" && (
        <div className="tab-content">
          <div className="section-header">
            <div>
              <h2>Pipeline Verification</h2>
              <p className="muted">
                Runs the pipeline on clean files, then compares every DB cell
                against the source to verify correctness.
              </p>
            </div>
            <button
              className="btn secondary"
              disabled={verifying}
              onClick={handleVerify}
            >
              {verifying ? (
                <>
                  <span className="btn-spinner" /> Verifying...
                </>
              ) : (
                "Run Verification"
              )}
            </button>
          </div>

          {verifying && (
            <LoadingState text="Processing clean files and comparing against source..." />
          )}
          {verifyError && <div className="banner err">{verifyError}</div>}

          {verifyResult && (
            <div className="card-list">
              {verifyResult.map((t) => {
                const isExpanded = verifyExpanded === t.table;
                const accClass =
                  t.overall_accuracy >= 99
                    ? "high"
                    : t.overall_accuracy >= 90
                      ? "med"
                      : "low";
                return (
                  <div key={t.table} className="card">
                    <div
                      className="card-header"
                      onClick={() =>
                        setVerifyExpanded(isExpanded ? null : t.table)
                      }
                    >
                      <div className="card-title-row">
                        <h3>{t.label}</h3>
                        <span className="card-meta">
                          {t.db_rows ?? 0} rows in DB
                        </span>
                      </div>
                      <div className="card-badges">
                        <span className={`accuracy-pill ${accClass}`}>
                          {t.overall_accuracy}%
                        </span>
                        <span className="pill green">
                          {t.correct_cells} correct
                        </span>
                        {t.wrong_cells > 0 && (
                          <span className="pill red">
                            {t.wrong_cells} wrong
                          </span>
                        )}
                        <span className="chevron">
                          {isExpanded ? "\u25B2" : "\u25BC"}
                        </span>
                      </div>
                    </div>

                    {isExpanded && (
                      <div className="card-body">
                        <div className="tag-row">
                          <span className="tag green">Source: {t.file}</span>
                        </div>
                        <div className="stat-grid">
                          <div>
                            <span className="stat-label">Source rows</span>
                            <span className="stat-val">{t.source_rows}</span>
                          </div>
                          <div>
                            <span className="stat-label">DB rows</span>
                            <span className="stat-val">{t.db_rows}</span>
                          </div>
                          <div>
                            <span className="stat-label">Matched keys</span>
                            <span className="stat-val">{t.matched_keys}</span>
                          </div>
                          <div>
                            <span className="stat-label">Missing from DB</span>
                            <span className="stat-val">
                              {t.missing_from_db}
                            </span>
                          </div>
                        </div>

                        <AccuracyBar
                          pct={t.overall_accuracy}
                          label={`${t.correct_cells} / ${t.total_cells} cells correct`}
                        />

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
                                {t.field_results?.map((f) => (
                                  <tr
                                    key={f.field}
                                    className={f.wrong > 0 ? "row-warn" : ""}
                                  >
                                    <td>
                                      <code>{f.field}</code>
                                    </td>
                                    <td>{f.total}</td>
                                    <td>{f.correct}</td>
                                    <td
                                      className={f.wrong > 0 ? "txt-red" : ""}
                                    >
                                      {f.wrong}
                                    </td>
                                    <td>
                                      <div className="mini-bar-wrap">
                                        <div className="mini-bar-track">
                                          <div
                                            className="mini-bar"
                                            style={{
                                              width: `${f.accuracy}%`,
                                              background:
                                                f.accuracy >= 99
                                                  ? "var(--green)"
                                                  : f.accuracy >= 90
                                                    ? "var(--yellow)"
                                                    : "var(--red)",
                                            }}
                                          />
                                        </div>
                                        <span>{f.accuracy}%</span>
                                      </div>
                                    </td>
                                    <td className="mismatch-cell">
                                      {f.mismatches?.slice(0, 2).map((m, i) => (
                                        <div key={i} className="mismatch-line">
                                          <span className="mismatch-key">
                                            {m.key}:
                                          </span>
                                          <span className="val-expected">
                                            {m.expected || "\u2205"}
                                          </span>
                                          <span className="arrow">
                                            {"\u2192"}
                                          </span>
                                          <span className="val-got">
                                            {m.got || "\u2205"}
                                          </span>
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
                            <h4>
                              Mismatch Details{" "}
                              <span className="muted">
                                ({t.wrong_cells} total)
                              </span>
                            </h4>
                            <div className="tbl-wrap">
                              <table className="tbl">
                                <thead>
                                  <tr>
                                    <th>Key</th>
                                    <th>Field</th>
                                    <th>Expected</th>
                                    <th>Got</th>
                                  </tr>
                                </thead>
                                <tbody>
                                  {t.mismatch_sample
                                    .slice(0, 20)
                                    .map((m, i) => (
                                      <tr key={i}>
                                        <td>{m.key}</td>
                                        <td>
                                          <code>{m.field}</code>
                                        </td>
                                        <td className="cell-expected">
                                          {m.expected || "\u2205"}
                                        </td>
                                        <td className="cell-got">
                                          {m.got || "\u2205"}
                                        </td>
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
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* ─── Tab: Cross-Validation ─── */}
      {activeTab === "cross" && (
        <div className="tab-content">
          <div className="section-header">
            <div>
              <h2>Cross-Validation</h2>
              <p className="muted">
                Validates via ground-truth comparison, cross-table joins,
                referential integrity, duplicate detection, and medical sanity
                checks.
              </p>
            </div>
            <button
              className="btn secondary"
              disabled={validating}
              onClick={handleCrossValidate}
            >
              {validating ? (
                <>
                  <span className="btn-spinner" /> Validating...
                </>
              ) : (
                "Run Cross-Validation"
              )}
            </button>
          </div>

          {validating && (
            <LoadingState text="Running cross-validation checks against the DB..." />
          )}
          {cvError && <div className="banner err">{cvError}</div>}

          {cvResult && (
            <>
              <div className="kpi-row">
                <KPI
                  value={`${cvResult.summary.score}%`}
                  label="Overall Score"
                  accent={cvResult.summary.score >= 90 ? "green" : "red"}
                />
                <KPI
                  value={cvResult.summary.passed}
                  label="Checks Passed"
                  accent="green"
                />
                <KPI
                  value={cvResult.summary.failed}
                  label="Checks Failed"
                  accent={cvResult.summary.failed > 0 ? "red" : undefined}
                />
                <KPI
                  value={cvResult.summary.total_checks}
                  label="Total Checks"
                />
              </div>

              <div className="card-list">
                {[
                  {
                    key: "ground_truth",
                    title: "Ground Truth vs DB",
                    icon: "GT",
                  },
                  {
                    key: "cross_table_joins",
                    title: "Cross-Table Joins",
                    icon: "JN",
                  },
                  {
                    key: "referential_integrity",
                    title: "Referential Integrity",
                    icon: "RI",
                  },
                  {
                    key: "duplicate_check",
                    title: "Duplicate Detection",
                    icon: "DK",
                  },
                  {
                    key: "medical_sanity",
                    title: "Medical Sanity",
                    icon: "MS",
                  },
                ].map((section) => {
                  const data = cvResult[section.key];
                  const checks = data?.checks || [];
                  const allPassed = checks.every((c) => c.passed);
                  const isOpen = cvExpanded === section.key;

                  return (
                    <div key={section.key} className="card">
                      <div
                        className="card-header"
                        onClick={() =>
                          setCvExpanded(isOpen ? null : section.key)
                        }
                      >
                        <div className="card-title-row">
                          <span className="section-icon">{section.icon}</span>
                          <h3>{section.title}</h3>
                          <span className="card-meta">
                            {checks.length} checks
                          </span>
                        </div>
                        <div className="card-badges">
                          <span
                            className={`pill ${allPassed ? "green" : "red"}`}
                          >
                            {allPassed
                              ? "ALL PASSED"
                              : `${checks.filter((c) => !c.passed).length} FAILED`}
                          </span>
                          <span className="chevron">
                            {isOpen ? "\u25B2" : "\u25BC"}
                          </span>
                        </div>
                      </div>

                      {isOpen && (
                        <div className="card-body">
                          {checks.map((check, i) => (
                            <div
                              key={i}
                              className={`check-row ${check.passed ? "" : "check-fail"}`}
                            >
                              <div className="check-header">
                                <span
                                  className={`check-badge ${check.passed ? "pass" : "fail"}`}
                                >
                                  {check.passed ? "PASS" : "FAIL"}
                                </span>
                                <span className="check-name">{check.name}</span>
                              </div>
                              <div className="check-stats">
                                {Object.entries(check)
                                  .filter(
                                    ([k, v]) =>
                                      ![
                                        "name",
                                        "passed",
                                        "mismatches",
                                        "conflict_samples",
                                        "contradiction_samples",
                                        "samples",
                                        "outlier_samples",
                                        "invalid_samples",
                                      ].includes(k) &&
                                      (typeof v === "number" ||
                                        typeof v === "string"),
                                  )
                                  .map(([k, v]) => (
                                    <span key={k} className="check-stat">
                                      <strong>{k.replace(/_/g, " ")}:</strong>{" "}
                                      {typeof v === "number" && v > 999
                                        ? v.toLocaleString()
                                        : v}
                                    </span>
                                  ))}
                              </div>

                              {(check.mismatches?.length > 0 ||
                                check.conflict_samples?.length > 0 ||
                                check.contradiction_samples?.length > 0 ||
                                check.samples?.length > 0 ||
                                check.outlier_samples?.length > 0 ||
                                check.invalid_samples?.length > 0) && (
                                <div className="check-samples">
                                  {(
                                    check.mismatches ||
                                    check.conflict_samples ||
                                    check.contradiction_samples ||
                                    check.samples ||
                                    check.outlier_samples ||
                                    check.invalid_samples ||
                                    []
                                  )
                                    .slice(0, 5)
                                    .map((s, j) => (
                                      <div key={j} className="sample-row">
                                        {Object.entries(s).map(([k, v]) => (
                                          <span key={k}>
                                            <strong>{k}:</strong>{" "}
                                            {Array.isArray(v)
                                              ? v.join(", ")
                                              : String(v)}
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
                  );
                })}
              </div>
            </>
          )}
        </div>
      )}

      {/* ─── Tab: Round-Trip ─── */}
      {activeTab === "roundtrip" && (
        <div className="tab-content">
          <div className="section-header">
            <div>
              <h2>Round-Trip Proof</h2>
              <p className="muted">
                Generates clean data, corrupts it with real error patterns, runs
                the pipeline, and verifies every recovered row matches the
                original.
              </p>
            </div>
            <button
              className="btn primary"
              disabled={rtRunning}
              onClick={handleRoundtrip}
            >
              {rtRunning ? (
                <>
                  <span className="btn-spinner" /> Testing...
                </>
              ) : (
                "Run Round-Trip Test"
              )}
            </button>
          </div>

          {rtRunning && (
            <LoadingState text="Generating clean data, corrupting it, running pipeline, comparing..." />
          )}
          {rtError && <div className="banner err">{rtError}</div>}

          {rtResult && (
            <>
              <div className="kpi-row">
                <KPI
                  value={`${rtResult.summary.overall_accuracy}%`}
                  label="Cell Accuracy"
                  accent={rtResult.summary.all_passed ? "green" : "red"}
                />
                <KPI
                  value={`${rtResult.summary.tables_passed}/${rtResult.summary.tables_total}`}
                  label="Tables Passed"
                />
                <KPI
                  value={rtResult.summary.total_cells_compared.toLocaleString()}
                  label="Cells Compared"
                />
                <KPI
                  value={rtResult.summary.total_phantom_keys}
                  label="Phantom Keys"
                  accent={
                    rtResult.summary.total_phantom_keys > 0 ? "red" : undefined
                  }
                />
              </div>

              <p className="info-line">
                Pipeline converged in <strong>{rtResult.iterations}</strong>{" "}
                iterations
              </p>

              <div className="card-list">
                {Object.entries(rtResult.tables).map(([key, t]) => {
                  const isOpen = rtExpanded === key;
                  return (
                    <div key={key} className="card">
                      <div
                        className="card-header"
                        onClick={() => setRtExpanded(isOpen ? null : key)}
                      >
                        <div className="card-title-row">
                          <h3>{t.label}</h3>
                          <span className="card-meta">
                            {t.clean_rows} clean {"\u2192"} {t.corrupted_rows}{" "}
                            corrupted {"\u2192"} {t.db_rows} recovered
                          </span>
                        </div>
                        <div className="card-badges">
                          <span
                            className={`accuracy-pill ${t.cell_accuracy >= 99 ? "high" : t.cell_accuracy >= 90 ? "med" : "low"}`}
                          >
                            {t.cell_accuracy}%
                          </span>
                          <span
                            className={`pill ${t.phantom_keys === 0 ? "green" : "red"}`}
                          >
                            {t.phantom_keys === 0
                              ? "No phantoms"
                              : `${t.phantom_keys} phantom keys`}
                          </span>
                          <span
                            className={`pill ${t.passed ? "green" : "red"}`}
                          >
                            {t.passed ? "PASSED" : "FAILED"}
                          </span>
                          <span className="chevron">
                            {isOpen ? "\u25B2" : "\u25BC"}
                          </span>
                        </div>
                      </div>

                      {isOpen && (
                        <div className="card-body">
                          <div className="stat-grid">
                            <div>
                              <span className="stat-label">Clean rows</span>
                              <span className="stat-val">{t.clean_rows}</span>
                            </div>
                            <div>
                              <span className="stat-label">Corrupted rows</span>
                              <span className="stat-val">
                                {t.corrupted_rows}
                              </span>
                            </div>
                            <div>
                              <span className="stat-label">DB rows</span>
                              <span className="stat-val">{t.db_rows}</span>
                            </div>
                            <div>
                              <span className="stat-label">Clean keys</span>
                              <span className="stat-val">{t.clean_keys}</span>
                            </div>
                            <div>
                              <span className="stat-label">DB keys</span>
                              <span className="stat-val">{t.db_keys}</span>
                            </div>
                            <div>
                              <span className="stat-label">Overlap keys</span>
                              <span className="stat-val">{t.overlap_keys}</span>
                            </div>
                            <div>
                              <span className="stat-label">Recovery rate</span>
                              <span className="stat-val">
                                {t.recovery_rate}%
                              </span>
                            </div>
                            <div>
                              <span className="stat-label">Phantom keys</span>
                              <span className="stat-val">{t.phantom_keys}</span>
                            </div>
                          </div>

                          <AccuracyBar
                            pct={t.cell_accuracy}
                            label={`${t.matching_cells.toLocaleString()} / ${t.total_cells.toLocaleString()} cells match original`}
                          />

                          {t.phantom_samples?.length > 0 && (
                            <div className="check-samples">
                              <strong>Phantom key samples:</strong>{" "}
                              {t.phantom_samples.join(", ")}
                            </div>
                          )}

                          {t.mismatches?.length > 0 && (
                            <div className="subsection">
                              <h4>
                                Mismatches{" "}
                                <span className="muted">
                                  ({t.wrong_cells} cells)
                                </span>
                              </h4>
                              <div className="tbl-wrap">
                                <table className="tbl">
                                  <thead>
                                    <tr>
                                      <th>Key</th>
                                      <th>Field</th>
                                      <th>Original</th>
                                      <th>DB</th>
                                    </tr>
                                  </thead>
                                  <tbody>
                                    {t.mismatches.map((m, i) => (
                                      <tr key={i}>
                                        <td>{m.key}</td>
                                        <td>
                                          <code>{m.field}</code>
                                        </td>
                                        <td className="cell-expected">
                                          {m.clean || "\u2205"}
                                        </td>
                                        <td className="cell-got">
                                          {m.db || "\u2205"}
                                        </td>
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
                  );
                })}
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
            {recentLogs.map((log) => {
              const dateStr = new Date(log.started_at).toLocaleString();
              return (
                <div key={log.id} className="recent-item">
                  <span
                    className="log-type-dot"
                    style={{
                      background:
                        {
                          pipeline: "#2563eb",
                          verification: "#16a34a",
                          cross_validation: "#ca8a04",
                          roundtrip: "#7c3aed",
                        }[log.run_type] || "#6b7280",
                    }}
                  />
                  <span className="recent-type">{log.run_type_label}</span>
                  <span className="recent-date">{dateStr}</span>
                  <span className="recent-stats">
                    {log.rows_inserted > 0 && (
                      <span className="badge ok">
                        {log.rows_inserted.toLocaleString()} rows
                      </span>
                    )}
                    {log.rows_failed > 0 && (
                      <span className="badge failed">
                        {log.rows_failed} rejected
                      </span>
                    )}
                    <span
                      className={`badge ${log.status === "ok" ? "ok" : "warn"}`}
                    >
                      {log.status === "ok" ? "Success" : "Warning"}
                    </span>
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

/* ─── Shared sub-components ─── */

function KPI({ value, label, accent }) {
  return (
    <div className={`kpi ${accent ? `kpi-${accent}` : ""}`}>
      <span className="kpi-value">{value}</span>
      <span className="kpi-label">{label}</span>
    </div>
  );
}

function AccuracyBar({ pct, label }) {
  return (
    <div className="accuracy-bar-wrap">
      <div className="accuracy-track">
        <div className="accuracy-fill" style={{ width: `${pct}%` }} />
      </div>
      <span className="accuracy-label">{label}</span>
    </div>
  );
}

function MiniTable({ rows, cols, variant }) {
  if (!rows?.length) return null;
  const columns = cols || Object.keys(rows[0]);
  return (
    <div className="tbl-wrap">
      <table className={`tbl ${variant === "error" ? "tbl-error" : ""}`}>
        <thead>
          <tr>
            {columns.map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {columns.map((k, j) => (
                <td key={j}>{row[k] ?? ""}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DataTable({ rows, variant }) {
  if (!rows?.length) return null;
  const cols = Object.keys(rows[0]);
  return (
    <div className="tbl-wrap">
      <table className={`tbl ${variant === "error" ? "tbl-error" : ""}`}>
        <thead>
          <tr>
            {cols.map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {cols.map((k, j) => (
                <td key={j}>{row[k] ?? ""}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function LoadingState({ text }) {
  return (
    <div className="loading-state">
      <div className="loader" />
      <p>{text}</p>
    </div>
  );
}
