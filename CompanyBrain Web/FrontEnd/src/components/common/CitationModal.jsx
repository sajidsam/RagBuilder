import { useLayoutEffect, useRef, useState } from 'react'

export default function CitationModal({ citation, onClose }) {
  const pageRef = useRef(null)
  const rowRef = useRef(null)
  const [boxStyle, setBoxStyle] = useState(null)

  useLayoutEffect(() => {
    if (!citation) return

    function measure() {
      const pageEl = pageRef.current
      const rowEl = rowRef.current
      if (!pageEl || !rowEl) return

      const pageRect = pageEl.getBoundingClientRect()
      const rowRect = rowEl.getBoundingClientRect()

      setBoxStyle({
        top: rowRect.top - pageRect.top - 2,
        left: rowRect.left - pageRect.left - 3,
        width: rowRect.width + 6,
        height: rowRect.height + 4,
      })
    }

    measure()
    window.addEventListener('resize', measure)
    return () => window.removeEventListener('resize', measure)
  }, [citation])

  if (!citation) return null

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
              {citation.title}
            </div>
            <div className="s">
              Page {citation.page} · highlighted text is the cited passage
            </div>
          </div>

          <button type="button" className="x" onClick={onClose}>
            Close
          </button>
        </div>

        <div className="modal-body">
          <div id="pageMock" className="page" ref={pageRef}>
            <h4>Travel and Expense Policy</h4>
            <p className="doc-meta">NORTHWIND LABS · FINANCE · VERSION 3.1</p>

            <h5>4. International travel</h5>
            <div className="sk w85" />
            <div className="sk w90" />
            <div className="sk w70" />

            <table id="pageTable" className="page-table">
              <thead>
                <tr>
                  <th>Region</th>
                  <th>Limit per trip</th>
                  <th>Approval</th>
                </tr>
              </thead>
              <tbody>
                {citation.rows.map((cells, idx) => {
                  const isCited = idx === citation.highlightedRowIndex
                  return (
                    <tr key={cells[0]} ref={isCited ? rowRef : null}>
                      <td>{cells[0]}</td>
                      <td>{cells[1]}</td>
                      <td>{cells[2]}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>

            <h5>4.2 Receipts</h5>
            <div className="sk w90" />
            <div className="sk w78" />
            <div className="sk w70" />

            {boxStyle && (
              <div className="bbox" style={boxStyle} aria-hidden="true">
                <span className="tag">Cited</span>
              </div>
            )}
          </div>
        </div>

        <div className="modal-foot">
          <span>
            doc_id: {citation.docId} · chunk {citation.chunk} · bbox from Docling
          </span>
          <span>Press Esc to close</span>
        </div>
      </div>
    </div>
  )
}
