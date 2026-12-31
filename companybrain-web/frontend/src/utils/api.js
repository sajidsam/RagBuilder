const API_BASE = (import.meta.env.VITE_API_URL || '/api').replace(/\/+$/, '')

async function requestJson(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    credentials: 'include',
    ...options,
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(data.detail || `Request failed (${response.status})`)
  }
  return data
}

export function getGoogleLoginUrl() {
  const directBase = (
    import.meta.env.VITE_API_URL || 'http://localhost:8000'
  ).replace(/\/+$/, '')
  return `${directBase}/auth/google/login?intent=drive`
}

export function getGoogleSignInUrl() {
  const directBase = (
    import.meta.env.VITE_API_URL || 'http://localhost:8000'
  ).replace(/\/+$/, '')
  const returnTo = encodeURIComponent(`${window.location.origin}/ask`)
  return `${directBase}/auth/google/login?intent=login&return_to=${returnTo}`
}

export async function signupUser({ name, email, password }) {
  return requestJson('/auth/signup', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, email, password }),
  })
}

export async function loginUser({ email, password }) {
  return requestJson('/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })
}

export async function logoutUser() {
  return requestJson('/auth/logout', { method: 'POST' })
}

export async function fetchCurrentUser() {
  return requestJson('/auth/me')
}

export async function fetchDocuments({ sourceType } = {}) {
  const params = new URLSearchParams()
  if (sourceType && sourceType !== 'all') {
    params.set('source_type', sourceType)
  }
  const qs = params.toString()
  return requestJson(`/documents${qs ? `?${qs}` : ''}`)
}

export async function fetchDocumentChunks(sourceId, page) {
  const params = new URLSearchParams({ source_id: sourceId })
  if (page !== undefined && page !== null) {
    params.set('page', String(page))
  }
  return requestJson(`/chunks?${params.toString()}`)
}

export function getOriginalDocumentUrl(citation) {
  if (!citation?.doc_id) return ''
  if (citation.source_type === 'mcp' && /^https?:\/\//i.test(citation.url || citation.doc_id)) {
    return citation.url || citation.doc_id
  }
  if (citation.source_type === 'drive' && citation.doc_id.startsWith('drive:')) {
    const driveFileId = citation.doc_id.slice('drive:'.length)
    return `https://drive.google.com/file/d/${encodeURIComponent(driveFileId)}/view`
  }
  const params = new URLSearchParams({ source_id: citation.doc_id })
  const isPdf =
    citation.mime === 'application/pdf' ||
    String(citation.doc || '').toLowerCase().endsWith('.pdf')
  const pageHash = isPdf && citation.page ? `#page=${citation.page}` : ''
  return `${API_BASE}/documents/file?${params.toString()}${pageHash}`
}

export async function triggerIngest({ source = 'fixture', full = false } = {}) {
  const params = new URLSearchParams({ source, full: String(full) })
  return requestJson(`/ingest?${params.toString()}`, { method: 'POST' })
}

export async function uploadDocuments(files) {
  const formData = new FormData()
  for (const file of files) {
    formData.append('files', file)
  }
  return requestJson('/upload', {
    method: 'POST',
    body: formData,
  })
}

export async function searchKeyword(query, limit = 10) {
  const params = new URLSearchParams({ q: query, limit: String(limit) })
  return requestJson(`/search/keyword?${params.toString()}`)
}

export async function searchHybrid(query, { limit = 10, folder } = {}) {
  const params = new URLSearchParams({ q: query, limit: String(limit) })
  if (folder) {
    params.set('folder', folder)
  }
  return requestJson(`/search?${params.toString()}`)
}

export async function askQuestion({ question, limit = 5, owner, mime, folder } = {}) {
  return requestJson('/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      question,
      limit,
      ...(owner ? { owner } : {}),
      ...(mime ? { mime } : {}),
      ...(folder ? { folder } : {}),
    }),
  })
}

export async function fetchGoogleAuthStatus() {
  return requestJson('/auth/google/status')
}

export async function fetchSeedStatus() {
  return requestJson('/seed/status')
}

export async function fetchOpsSummary(limit = 50) {
  return requestJson(`/ops/summary?limit=${limit}`)
}
