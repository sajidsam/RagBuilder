import { useEffect, useState } from 'react'
import { fetchDocumentChunks } from '../../utils/api'

export default function CitationModal({ citation, onClose }) {
  const [loaded, setLoaded] = useState({ key: '', chunks: [] })
  const currentKey = citation?.doc_id
    ? `${citation.doc_id}:${citation.page ?? ''}`
    : ''

  useEffect(() => {
    if (!currentKey || !citation?.doc_id) return undefined

    let active = true
    fetchDocumentChunks(citation.doc_id, citation.page)
      .then((data) => {
        if (!active) return
        setLoaded({ key: currentKey, chunks: data.chunks || [] })
      })
      .catch(() => {
        if (!active) return
        setLoaded({ key: currentKey, chunks: [] })
      })

    return () => {
      active = false
    }
  }, [currentKey, citation])

  if (!citation) return null

  const loading = Boolean(currentKey) && loaded.key !== currentKey
  const pageChunks = loaded.key === currentKey ? loaded.chunks : []

  const headingsText = Array.isArray(citation.headings) && citation.headings.length > 0
    ? citation.headings.join(' > ')
    : null

  const chunksToRender =
    pageChunks.length > 0
      ? pageChunks
      : [
          {
            chunk_id: citation.chunk_id || 'cited',
            chunk_index: 0,
            page: citation.page,
            headings: citation.headings || [],
            text: citation.snippet,
          },
        ]

  return (
    <div
      id="citeModal"
      className="modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="citeModalTitle"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div className="modal-card">
        <div className="modal-head">
          <div>
            <div id="citeModalTitle" className="t">
              {citation.title || citation.doc}
            </div>
            <div className="s">
              Page {citation.page} · {citation.doc}
            </div>
          </div>

          <button type="button" className="x" onClick={onClose}>
            Close
          </button>
        </div>

        <div className="modal-body">
          <div id="pageMock" className="page">
            <div className="page-head-row">
              <div>
                <h4>{citation.title || citation.doc}</h4>
                <p className="doc-meta">
                  {(citation.source_type || 'document').toUpperCase()} · PAGE {citation.page}
                  {citation.owner ? ` · OWNER: ${citation.owner}` : ''}
                </p>
              </div>
              {citation.source_type && (
                <span className={`pill ${citation.source_type}`}>
                  {citation.source_type}
                </span>
              )}
            </div>

            {headingsText && <h5>{headingsText}</h5>}

            {loading ? (
              <div className="page-loading">Loading page chunks...</div>
            ) : (
              <div className="page-chunks">
                {chunksToRender.map((ch) => {
                  const isCited =
                    ch.chunk_id === citation.chunk_id ||
                    (pageChunks.length === 0 && ch.text === citation.snippet)
                  const chunkHeading =
                    Array.isArray(ch.headings) && ch.headings.length > 0
                      ? ch.headings.join(' > ')
                      : ''
                  return (
                    <div
                      key={ch.chunk_id}
                      className={`page-chunk${isCited ? ' cited' : ''}`}
                    >
                      <div className="page-chunk-bar">
                        <span>
                          {chunkHeading || `Chunk #${(ch.chunk_index ?? 0) + 1}`}
                        </span>
                        {isCited && <span className="cited-tag">Cited passage</span>}
                      </div>
                      <pre className="page-chunk-text">{ch.text}</pre>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>

        <div className="modal-foot">
          <span>
            source_id: {citation.doc_id} · chunk: {citation.chunk_id}
            {typeof citation.score === 'number'
              ? ` · RRF score ${citation.score.toFixed(4)}`
              : ''}
          </span>
          <span>Press Esc to close</span>
        </div>
      </div>
    </div>
  )
}
