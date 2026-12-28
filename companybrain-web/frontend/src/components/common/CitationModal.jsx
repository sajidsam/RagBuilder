import { getOriginalDocumentUrl } from '../../utils/api'

export default function CitationModal({ citation, onClose }) {
  if (!citation) return null

  const headingsText =
    Array.isArray(citation.headings) && citation.headings.length > 0
      ? citation.headings.join(' > ')
      : null
  const originalUrl = getOriginalDocumentUrl(citation)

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

          <div className="modal-actions">
            {originalUrl && (
              <a
                href={originalUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="btn sm"
              >
                Open original ↗
              </a>
            )}
            <button type="button" className="x" onClick={onClose}>
              Close
            </button>
          </div>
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

            <div className="page-chunks">
              <div className="page-chunk cited">
                <div className="page-chunk-bar">
                  <span>{headingsText || 'Cited text'}</span>
                  <span className="cited-tag">Cited passage</span>
                </div>
                <pre className="page-chunk-text">{citation.snippet}</pre>
              </div>
            </div>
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
