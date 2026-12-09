import { useEffect } from 'react'

export default function ChunksModal({ doc, chunks, loading, error, onClose }) {
  useEffect(() => {
    if (!doc) return undefined
    function handleKeyDown(e) {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [doc, onClose])

  if (!doc) return null

  return (
    <div
      className="modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="chunksModalTitle"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div className="modal-card">
        <div className="modal-head">
          <div>
            <div id="chunksModalTitle" className="t">
              {doc.path}
            </div>
            <div className="s">
              {doc.source_type} · {chunks.length} chunks · pages:{' '}
              {Array.isArray(doc.pages) && doc.pages.length > 0
                ? doc.pages.join(', ')
                : '1'}
            </div>
          </div>

          <button type="button" className="x" onClick={onClose}>
            Close
          </button>
        </div>

        <div className="modal-body chunk-modal-body">
          {loading && <div className="chunk-empty">Loading chunks...</div>}
          {error && <div className="banner-err">{error}</div>}
          {!loading && !error && chunks.length === 0 && (
            <div className="chunk-empty">No chunks stored for this document.</div>
          )}
          {!loading && !error && chunks.length > 0 && (
            <div className="chunk-list">
              {chunks.map((chunk) => (
                <article key={chunk.chunk_id} className="chunk-item">
                  <div className="chunk-meta">
                    <div className="pill-row">
                      <span className="pill ready">Chunk #{chunk.chunk_index}</span>
                      <span className="pill">Page {chunk.page}</span>
                      {Array.isArray(chunk.headings) &&
                        chunk.headings.map((h) => (
                          <span key={h} className="pill drive">
                            {h}
                          </span>
                        ))}
                    </div>
                    <code title="chunk_id">{chunk.chunk_id}</code>
                  </div>
                  <pre className="chunk-text">{chunk.text}</pre>
                </article>
              ))}
            </div>
          )}
        </div>

        <div className="modal-foot">
          <span>
            source_id: {doc.source_id} · checksum: {doc.checksum?.slice(0, 12)}...
          </span>
          <span>Press Esc to close</span>
        </div>
      </div>
    </div>
  )
}
