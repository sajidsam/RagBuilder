import { useCallback, useEffect, useState } from 'react'
import ChunksModal from '../common/ChunksModal'
import {
  fetchDocumentChunks,
  fetchDocuments,
  fetchGoogleAuthStatus,
  fetchSeedStatus,
  getGoogleLoginUrl,
  searchHybrid,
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

  const [searchQuery, setSearchQuery] = useState('')
  const [searchType, setSearchType] = useState('hybrid')
  const [searchResults, setSearchResults] = useState([])
  const [searchMeta, setSearchMeta] = useState(null)
  const [searchLoading, setSearchLoading] = useState(false)
  const [searchError, setSearchError] = useState('')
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
      if (res.indexed_documents === 0 && res.skipped_documents > 0) {
        onNotify?.(
          `Sync (${res.source_type}): up to date (${res.skipped_documents} unchanged)`,
        )
      } else {
        onNotify?.(
          `Sync (${res.source_type}): ${res.indexed_documents} indexed, ${res.skipped_documents} skipped`,
        )
      }
      await loadDocuments()
    } catch (err) {
      const msg = err.message || 'Sync failed'
      if (
        source === 'drive' &&
        /expired|not authorized|invalid_grant/i.test(msg)
      ) {
        onNotify?.('Google Drive session expired — redirecting to re-authorize...')
        window.open(getGoogleLoginUrl(), '_blank', 'noopener,noreferrer')
        return
      }
      onNotify?.(msg)
    } finally {
      setSyncingSource('')
    }
  }

  async function runChunkSearch(e, overrideType) {
    if (e) e.preventDefault()
    const trimmed = searchQuery.trim()
    if (!trimmed) return
    const activeType = overrideType || searchType
    setSearchLoading(true)
    setSearchError('')
    try {
      if (activeType === 'keyword') {
        const data = await searchKeyword(trimmed, 10)
        setSearchResults(data.results || [])
        setSearchMeta({ type: 'keyword', count: (data.results || []).length })
      } else {
        const data = await searchHybrid(trimmed, { limit: 10 })
        setSearchResults(data.results || [])
        setSearchMeta({
          type: 'hybrid',
          vectorCount: data.vector_count ?? 0,
          keywordCount: data.keyword_count ?? 0,
        })
      }
    } catch (err) {
      setSearchError(err.message || 'Search failed')
    } finally {
      setSearchLoading(false)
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
    <div className="docs-page">
      <div className="card pad docs-card">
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
              Hybrid Search (RRF)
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

            <div className="table-wrap docs-table-wrap">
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
          <div className="docs-search-pane">
            <form className="toolbar" onSubmit={runChunkSearch}>
              <div className="search" style={{ flex: 1 }}>
                <input
                  type="search"
                  style={{ width: '100%' }}
                  placeholder="Search chunks (e.g. international travel reimbursement, Q3 budget, vacaciones)"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
              </div>

              <div className="pill-row">
                <button
                  type="button"
                  className={`pill ${searchType === 'hybrid' ? 'ready' : ''}`}
                  onClick={() => {
                    setSearchType('hybrid')
                    if (searchQuery.trim()) runChunkSearch(null, 'hybrid')
                  }}
                >
                  Hybrid (RRF)
                </button>
                <button
                  type="button"
                  className={`pill ${searchType === 'keyword' ? 'ready' : ''}`}
                  onClick={() => {
                    setSearchType('keyword')
                    if (searchQuery.trim()) runChunkSearch(null, 'keyword')
                  }}
                >
                  Keyword only
                </button>
                <button type="submit" className="btn sm" disabled={searchLoading}>
                  {searchLoading ? 'Searching...' : 'Search'}
                </button>
              </div>
            </form>

            {searchMeta && !searchLoading && (
              <div className="pill-row" style={{ marginBottom: '12px' }}>
                {searchMeta.type === 'hybrid' ? (
                  <>
                    <span className="pill ready">
                      RRF merged ({searchResults.length})
                    </span>
                    <span className="pill drive">
                      Vector hits: {searchMeta.vectorCount}
                    </span>
                    <span className="pill fixture">
                      Keyword hits: {searchMeta.keywordCount}
                    </span>
                  </>
                ) : (
                  <span className="pill fixture">
                    Postgres FTS results: {searchMeta.count}
                  </span>
                )}
              </div>
            )}

            {searchError && <div className="banner-err">{searchError}</div>}

            {!searchLoading &&
              searchResults.length === 0 &&
              searchQuery.trim() &&
              !searchError && (
                <div className="chunk-empty">No matching chunks found.</div>
              )}

            <div className="chunk-list docs-search-results">
              {searchResults.map((item) => (
                <article key={item.chunk_id} className="chunk-item">
                  <div className="chunk-meta">
                    <div className="pill-row">
                      <span className="pill ready">
                        {searchType === 'hybrid' ? 'RRF' : 'Score'}{' '}
                        {Number(item.score || 0).toFixed(4)}
                      </span>
                      {item.vector_rank != null && (
                        <span className="pill drive">Vec #{item.vector_rank}</span>
                      )}
                      {item.keyword_rank != null && (
                        <span className="pill fixture">
                          KW #{item.keyword_rank}
                        </span>
                      )}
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
    </div>
  )
}
