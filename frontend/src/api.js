const API_URL = 'http://localhost:8000/api'

async function _logError(message, detail = {}, path = '') {
  try {
    await fetch(`${API_URL}/error-log/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ source: 'frontend', level: 'error', message, detail, path }),
    })
  } catch {} // never throw from logger
}

// Capture unhandled JS errors globally
if (typeof window !== 'undefined') {
  window.addEventListener('error', e => {
    _logError(e.message, { filename: e.filename, lineno: e.lineno, colno: e.colno }, e.filename || '')
  })
  window.addEventListener('unhandledrejection', e => {
    _logError(String(e.reason), {}, '')
  })
}

async function request(path, options = {}) {
  const res = await fetch(`${API_URL}${path}`, options)
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: res.statusText }))
    const message = err.error || err.detail || res.statusText
    if (path !== '/error-log/') {
      _logError(message, { status: res.status, endpoint: path }, path)
    }
    throw new Error(message)
  }
  return res.json()
}

export async function healthCheck() {
  return request('/health/')
}

export async function runPipeline(signal) {
  return request('/pipeline/', { method: 'POST', signal })
}

export async function runVerification(signal) {
  return request('/verify/', { method: 'POST', signal })
}

export async function getStats() {
  return request('/stats/')
}

export async function runCrossValidation(signal) {
  return request('/cross-validate/', { method: 'POST', signal })
}

export async function runRoundtripTest(signal) {
  return request('/roundtrip/', { method: 'POST', signal })
}

export async function getImportLogs() {
  return request('/import-logs/')
}

export async function runAccuracyTest(signal) {
  return request('/accuracy-test/', { method: 'POST', signal })
}

export async function runValidation(signal) {
  return request('/validate/', { method: 'POST', signal })
}

export async function runClinicHarmonization({ dryRun = false, signal } = {}) {
  const params = 'verbose=1' + (dryRun ? '&dry_run=1' : '')
  return request(`/clinic-harmonize/?${params}`, { method: 'POST', signal })
}

export async function getLlmStatus() {
  return request('/llm/status/')
}

export async function llmChat({ messages, model }) {
  return request('/llm/chat/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ messages, model }),
  })
}

export async function runNursingAnalysis({ caseId, limit = 20 } = {}) {
  const params = new URLSearchParams()
  if (caseId) params.set('case_id', caseId)
  params.set('limit', limit)
  return request(`/llm/nursing/?${params}`, { method: 'POST' })
}

export async function runAnomalyDetection({ limit = 10 } = {}) {
  return request(`/llm/anomalies/?limit=${limit}`, { method: 'POST' })
}

// ── Upload → Normalize → Flag → Edit workflow ──

export async function uploadAndNormalize(files, signal) {
  const form = new FormData()
  files.forEach(f => form.append('files', f))
  const res = await fetch(`${API_URL}/upload-normalize/`, { method: 'POST', body: form, signal })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: res.statusText }))
    throw new Error(err.error || err.detail || res.statusText)
  }
  return res.json()
}

export async function editRow({ sessionId, tableName, rowIndex, field, value }) {
  return request('/edit-row/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, table_name: tableName, row_index: rowIndex, field, value }),
  })
}

export async function bulkEdit({ sessionId, tableName, edits }) {
  return request('/bulk-edit/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, table_name: tableName, edits }),
  })
}

export async function reflagTable({ sessionId, tableName }) {
  return request('/reflag/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, table_name: tableName }),
  })
}

export async function getSession(sessionId) {
  return request(`/session/${sessionId}/`)
}

export function exportCleanUrl(sessionId, tableName) {
  return `${API_URL}/export-clean/${sessionId}/${tableName}/`
}

export async function updateMapping({ sessionId, tableName, mapping }) {
  return request('/update-mapping/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, table_name: tableName, mapping }),
  })
}

export function exportMappedUrl(sessionId, tableName, cleanOnly = false) {
  return `${API_URL}/export-mapped/${sessionId}/${tableName}/${cleanOnly ? '?clean_only=1' : ''}`
}

export async function getAvailableFields(tableName) {
  return request(`/fields/${tableName}/`)
}

export async function saveToDb({ sessionId, cleanOnly = true, signal }) {
  return request('/save-to-db/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, clean_only: cleanOnly }),
    signal,
  })
}

export async function getDbStats() {
  return request('/stats/')
}

export function exportClinicZipUrl(sessionId, clinicName) {
  return `${API_URL}/export-clinic/${sessionId}/${encodeURIComponent(clinicName)}/`
}

export function exportMegaUrl(sessionId) {
  return `${API_URL}/export-mega/${sessionId}/`
}

export function exportSqliteUrl(sessionId, clinicName = null) {
  if (clinicName) {
    return `${API_URL}/export-sqlite/${sessionId}/${encodeURIComponent(clinicName)}/`
  }
  return `${API_URL}/export-sqlite/${sessionId}/`
}

export async function listApiKeys() {
  return request('/keys/')
}

export async function generateApiKey(label = '') {
  return request('/keys/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ label }),
  })
}

export async function deleteApiKey(id) {
  return request(`/keys/${id}/`, { method: 'DELETE' })
}

export function dataEndpointUrl(tableName, apiKey, format = 'json') {
  return `${API_URL}/data/${tableName}/?api_key=${apiKey}&format=${format}`
}

// ── Clinics ──
export async function getClinics() {
  return request('/clinics/')
}

// ── Error Log ──
export async function getErrorLog({ source = '' } = {}) {
  const params = source ? `?source=${source}` : ''
  return request(`/error-log/${params}`)
}

export async function clearErrorLog() {
  return request('/error-log/', { method: 'DELETE' })
}

export async function logError(message, detail = {}, path = '') {
  return _logError(message, detail, path)
}
