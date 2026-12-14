import { useCallback, useEffect, useState } from 'react'
import ChunksModal from '../common/ChunksModal'
import {
  fetchDocumentChunks,
  fetchDocuments,
  fetchGoogleAuthStatus,
  fetchSeedStatus,
  getGoogleLoginUrl,
  searchKeyword,
  triggerIngest,
} from '../../utils/api'

function formatDocType(doc) {
  const ext = doc.path?.split('.').pop()?.toUpperCase()
  if (doc.mime === 'application/vnd.google-apps.spreadsheet') return 'GSHEET'
  if (doc.mime === 'application/vnd.google-apps.document') return 'GDOC'
  if (doc.mime === 'application/vnd.google-apps.presentation') return 'GSLIDE'
  return ext || doc.mime || '-'
}

function formatPages(pages) {
  if (!Array.isArray(pages) || pages.length === 0) return '-'
  if (pages.length === 1) return String(pages[0])
  return `${pages[0]}–${pages[pages.length - 1]} (${pages.length})`
}

function formatDate(value) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return date.toLocaleString()
}

export default function DocumentsPage({ onNotify }) {
  const [mode, setMode] = useState('docs')
  const [docs, setDocs] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [syncingSource, setSyncingSource] = useState('')
  const [query, setQuery] = useState('')
  const [sourceFilter, setSourceFilter] = useState('all')

  const [selectedDoc, setSelectedDoc] = useState(null)
  const [chunks, setChunks] = useState([])
  const [chunksLoading, setChunksLoading] = useState(false)
  const [chunksError, setChunksError] = useState('')

  const [kwQuery, setKwQuery] = useState('')
  const [kwResults, setKwResults] = useState([])
  const [kwLoading, setKwLoading] = useState(false)
  const [kwError, setKwError] = useState('')
  const [seedState, setSeedState] = useState('idle')

  const loadDocuments = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await fetchDocuments()
      setDocs(data.documents || [])
    } catch (err) {
      setError(err.message || 'Could not load documents from backend')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    let timer = null

    async function refresh() {
      try {
        const [docData, seedData] = await Promise.all([
          fetchDocuments(),
          fetchSeedStatus().catch(() => ({ state: 'idle' })),
        ])
        if (!active) return
        const nextDocs = docData.documents || []
        const nextSeedState = seedData.state || 'idle'
        setDocs(nextDocs)
        setSeedState(nextSeedState)
        setError('')
        if (nextDocs.length === 0 && nextSeedState === 'running') {
          timer = setTimeout(refresh, 4000)
        }
      } catch (err) {
        if (!active) return
        setError(err.message || 'Could not load documents from backend')
      } finally {
        if (active) setLoading(false)
      }
    }

    refresh()
    return () => {
      active = false
      if (timer) clearTimeout(timer)
    }
  }, [])

  async function handleOpenChunks(doc) {
    setSelectedDoc(doc)
    setChunks([])
    setChunksError('')
    setChunksLoading(true)
    try {
      const data = await fetchDocumentChunks(doc.source_id)
      setChunks(data.chunks || [])
    } catch (err) {
      setChunksError(err.message || 'Failed to load chunks')
    } finally {
      setChunksLoading(false)
    }
  }

  async function handleSync(source) {
    setSyncingSource(source)
    try {
      if (source === 'drive') {
        const status = await fetchGoogleAuthStatus()
        if (!status.drive_authorized) {
          onNotify?.('Redirecting to Google Drive sign-in...')
          window.open(getGoogleLoginUrl(), '_blank', 'noopener,noreferrer')
          setSyncingSource('')
          return
        }
      }
      const res = await triggerIngest({ source })
      onNotify?.(
        `Sync (${res.source_type}): ${res.indexed_documents} indexed, ${res.skipped_documents} skipped`,
      )
      await loadDocuments()
    } catch (err) {
      onNotify?.(err.message || 'Sync failed')
    } finally {
      setSyncingSource('')
    }
  }

  async function handleKeywordSearch(e) {
    e.preventDefault()
    const trimmed = kwQuery.trim()
    if (!trimmed) return
    setKwLoading(true)
    setKwError('')
    try {
      const data = await searchKeyword(trimmed, 15)
      setKwResults(data.results || [])
    } catch (err) {
      setKwError(err.message || 'Keyword search failed')
    } finally {
      setKwLoading(false)
    }
  }

  const normalized = query.trim().toLowerCase()
  const filtered = docs.filter((doc) => {
    if (sourceFilter !== 'all' && doc.source_type !== sourceFilter) return false
    if (!normalized) return true
    return (
      (doc.path || '').toLowerCase().includes(normalized) ||
      (doc.owner || '').toLowerCase().includes(normalized) ||
      (doc.mime || '').toLowerCase().includes(normalized) ||
      (doc.source_type || '').toLowerCase().includes(normalized)
    )
  })

  const totalChunks = docs.reduce((sum, d) => sum + Number(d.chunk_count || 0), 0)

  return (
    <>
      <div className="card pad">
        <div className="toolbar">
          <div className="pill-row">
            <button
              type="button"
              className={`btn sm ${mode === 'docs' ? '' : 'secondary'}`}
              onClick={() => setMode('docs')}
            >
              Documents ({docs.length})
            </button>
            <button
              type="button"
              className={`btn sm ${mode === 'search' ? '' : 'secondary'}`}
              onClick={() => setMode('search')}
            >
              Keyword Search (Postgres FTS)
            </button>
          </div>

          <div className="pill-row">
            <button
              type="button"
              className="btn sm secondary"
              disabled={Boolean(syncingSource)}
              onClick={() => handleSync('fixture')}
            >
              {syncingSource === 'fixture' ? 'Syncing Local...' : 'Sync Local'}
            </button>
            <button
              type="button"
              className="btn sm secondary"
              disabled={Boolean(syncingSource)}
              onClick={() => handleSync('drive')}
            >
              {syncingSource === 'drive' ? 'Syncing Drive...' : 'Sync Drive'}
            </button>
          </div>
        </div>

        {error && (
          <div className="banner-err">
            {error} — Make sure FastAPI is running on <code>http://localhost:8000</code>.
          </div>
        )}

        {mode === 'docs' ? (
          <>
            <div className="toolbar">
              <div className="search">
                <input
                  type="search"
                  aria-label="Filter documents"
                  placeholder="Filter by path, owner, or type"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </div>

              <div className="pill-row">
                {['all', 'fixture', 'drive', 'upload'].map((src) => (
                  <button
                    key={src}
                    type="button"
                    className={`pill ${sourceFilter === src ? 'ready' : ''}`}
                    onClick={() => setSourceFilter(src)}
                  >
                    {src}
                  </button>
                ))}
                <span className="pill ready">{docs.length} docs</span>
                <span className="pill">{totalChunks} chunks</span>
              </div>
            </div>

            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Document</th>
                    <th>Type</th>
                    <th>Pages</th>
                    <th>Chunks</th>
                    <th>Owner</th>
                    <th>Source</th>
                    <th>Updated</th>
                    <th>Inspect</th>
                  </tr>
                </thead>
                <tbody>
                  {loading && (
                    <tr>
                      <td colSpan={8} style={{ color: 'var(--muted)' }}>
                        Loading indexed documents...
                      </td>
                    </tr>
                  )}
                  {!loading &&
                    filtered.map((doc) => (
                      <tr key={doc.source_id}>
                        <td>{doc.path}</td>
                        <td>{formatDocType(doc)}</td>
                        <td>{formatPages(doc.pages)}</td>
                        <td>{doc.chunk_count ?? 0}</td>
                        <td>{doc.owner}</td>
                        <td>
                          <span className={`pill ${doc.source_type}`}>
                            {doc.source_type}
                          </span>
                        </td>
                        <td>{formatDate(doc.updated_at)}</td>
                        <td>
                          <button
                            type="button"
                            className="btn sm secondary"
                            onClick={() => handleOpenChunks(doc)}
                          >
                            View chunks
                          </button>
                        </td>
                      </tr>
                    ))}
                  {!loading && filtered.length === 0 && (
                    <tr>
                      <td colSpan={8} style={{ color: 'var(--muted)' }}>
                        {docs.length === 0
                          ? seedState === 'running'
                            ? 'Auto-seeding corpus documents in background... This page will update automatically.'
                            : 'No documents indexed yet. Click "Sync Local" or upload files.'
                          : `No documents match "${query}".`}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <div>
            <form className="toolbar" onSubmit={handleKeywordSearch}>
              <div className="search" style={{ flex: 1 }}>
                <input
                  type="search"
                  style={{ width: '100%' }}
                  placeholder="Search chunks via PostgreSQL Full-Text Search (e.g. travel reimbursement, budget)"
                  value={kwQuery}
                  onChange={(e) => setKwQuery(e.target.value)}
                />
              </div>
              <button type="submit" className="btn sm" disabled={kwLoading}>
                {kwLoading ? 'Searching...' : 'Search Chunks'}
              </button>
            </form>

            {kwError && <div className="banner-err">{kwError}</div>}

            {!kwLoading && kwResults.length === 0 && kwQuery.trim() && !kwError && (
              <div className="chunk-empty">No matching chunks found.</div>
            )}

            <div className="chunk-list">
              {kwResults.map((item) => (
                <article key={item.chunk_id} className="chunk-item">
                  <div className="chunk-meta">
                    <div className="pill-row">
                      <span className="pill ready">
                        Score {Number(item.score || 0).toFixed(4)}
                      </span>
                      <span className={`pill ${item.source_type}`}>
                        {item.source_type}
                      </span>
                      <span className="pill">{item.doc}</span>
                      <span className="pill">Page {item.page}</span>
                    </div>
                    <code>{item.chunk_id}</code>
                  </div>
                  <pre className="chunk-text">{item.snippet}</pre>
                </article>
              ))}
            </div>
          </div>
        )}
      </div>

      <ChunksModal
        doc={selectedDoc}
        chunks={chunks}
        loading={chunksLoading}
        error={chunksError}
        onClose={() => setSelectedDoc(null)}
      />
    </>
  )
}
