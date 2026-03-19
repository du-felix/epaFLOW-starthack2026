const API_URL = 'http://localhost:8000/api'

async function request(path, options = {}) {
  const res = await fetch(`${API_URL}${path}`, options)
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: res.statusText }))
    throw new Error(err.error || err.detail || res.statusText)
  }
  return res.json()
}

export async function healthCheck() {
  return request('/health/')
}

export async function runPipeline() {
  return request('/pipeline/', { method: 'POST' })
}

export async function runVerification() {
  return request('/verify/', { method: 'POST' })
}

export async function getStats() {
  return request('/stats/')
}

export async function runCrossValidation() {
  return request('/cross-validate/', { method: 'POST' })
}

export async function runRoundtripTest() {
  return request('/roundtrip/', { method: 'POST' })
}

export async function getImportLogs() {
  return request('/import-logs/')
}

export async function runAccuracyTest() {
  return request('/accuracy-test/', { method: 'POST' })
}

export async function runValidation() {
  return request('/validate/', { method: 'POST' })
}

export async function runClinicHarmonization({ dryRun = false } = {}) {
  const params = 'verbose=1' + (dryRun ? '&dry_run=1' : '')
  return request(`/clinic-harmonize/?${params}`, { method: 'POST' })
}

export async function getLlmStatus() {
  return request('/llm/status/')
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

export async function uploadAndNormalize(files) {
  const form = new FormData()
  files.forEach(f => form.append('files', f))
  const res = await fetch(`${API_URL}/upload-normalize/`, { method: 'POST', body: form })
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

export async function saveToDb({ sessionId, cleanOnly = true }) {
  return request('/save-to-db/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, clean_only: cleanOnly }),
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

export function dataEndpointUrl(tableName, apiKey, format = 'json') {
  return `${API_URL}/data/${tableName}/?api_key=${apiKey}&format=${format}`
}
