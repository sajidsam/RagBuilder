import { useState } from 'react'
import { DOCUMENTS } from '../../data/demoData'

export default function DocumentsPage() {
  const [query, setQuery] = useState('')
  const normalized = query.trim().toLowerCase()

  const filtered = DOCUMENTS.filter((doc) => {
    if (!normalized) return true
    return (
      doc.name.toLowerCase().includes(normalized) ||
      doc.owner.toLowerCase().includes(normalized) ||
      doc.type.toLowerCase().includes(normalized)
    )
  })

  return (
    <div className="card pad">
      <div className="toolbar">
        <div className="search">
          <input
            type="search"
            aria-label="Filter documents"
            placeholder="Filter by name, owner, or type"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>

        <div className="pill-row">
          <span className="pill ready">23 ready</span>
          <span className="pill">2 processing</span>
        </div>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Document</th>
              <th>Type</th>
              <th>Pages</th>
              <th>Owner</th>
              <th>Source</th>
              <th>Updated</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((doc) => (
              <tr key={doc.name}>
                <td>{doc.name}</td>
                <td>{doc.type}</td>
                <td>{doc.pages}</td>
                <td>{doc.owner}</td>
                <td>
                  <span className={`pill ${doc.source}`}>{doc.source}</span>
                </td>
                <td>{doc.updated}</td>
                <td>
                  <span className="pill ready">{doc.status}</span>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={7} style={{ color: 'var(--muted)' }}>
                  No documents match &ldquo;{query}&rdquo;.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
