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

export async function runAccuracyTest() {
  return request('/accuracy-test/', { method: 'POST' })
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
