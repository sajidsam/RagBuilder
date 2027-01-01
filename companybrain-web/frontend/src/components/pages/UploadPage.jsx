import { useState } from 'react'
import { uploadDocuments } from '../../utils/api'

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export default function UploadPage({ onNotify }) {
  const [dragging, setDragging] = useState(false)
  const [items, setItems] = useState([])

  async function enqueueFiles(fileList) {
    const picked = Array.from(fileList || [])
    if (picked.length === 0) return

    const placeholders = picked.map((file, index) => ({
      id: `${Date.now()}-${index}-${file.name}`,
      name: file.name,
      size: formatBytes(file.size),
      progress: 40,
      status: 'extracting',
      detail: 'Docling extracting & chunking...',
    }))

    setItems((prev) => [...placeholders, ...prev])

    try {
      const data = await uploadDocuments(picked)
      const results = data.results || []

      setItems((prev) =>
        prev.map((entry) => {
          const matchIndex = placeholders.findIndex((p) => p.id === entry.id)
          if (matchIndex === -1) return entry
          const res = results[matchIndex]
          if (!res) {
            return { ...entry, progress: 100, status: 'error', detail: 'Empty file' }
          }
          if (res.status === 'skipped_duplicate') {
            return {
              ...entry,
              progress: 100,
              status: 'duplicate',
              detail: 'Duplicate checksum — skipped',
            }
          }
          return {
            ...entry,
            progress: 100,
            status: 'ready',
            detail: `${res.chunks_written} chunks stored`,
          }
        }),
      )

      const indexedCount = results.filter((r) => r.status === 'indexed').length
      const dupCount = results.filter((r) => r.status === 'skipped_duplicate').length
      onNotify?.(
        `Upload complete: ${indexedCount} indexed, ${dupCount} duplicate skipped`,
      )
    } catch (err) {
      setItems((prev) =>
        prev.map((entry) =>
          placeholders.some((p) => p.id === entry.id)
            ? {
                ...entry,
                progress: 100,
                status: 'error',
                detail: err.message || 'Upload failed',
              }
            : entry,
        ),
      )
      onNotify?.(err.message || 'Upload failed')
    }
  }

  function handleDrop(e) {
    e.preventDefault()
    setDragging(false)
    enqueueFiles(e.dataTransfer.files)
  }

  return (
    <div className="page-inner">
      <div className="card pad">
      <div
        className={`drop${dragging ? ' drag' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
      >
        <h3>Upload a document</h3>
        <p>
          PDF, DOCX, PPTX, XLSX, CSV, or an image. Docling extracts the text,
          tables, and page data into PostgreSQL.
        </p>
        <label className="btn">
          Choose files
          <input
            type="file"
            multiple
            onChange={(e) => {
              enqueueFiles(e.target.files)
              e.target.value = ''
            }}
          />
        </label>
      </div>

      <p className="upload-note">
        Uploads go through the same SHA-256 checksum test as Drive files. A file
        that is already indexed does not make a duplicate.
      </p>

      <div className={`queue${items.length === 0 ? ' hidden' : ''}`}>
        {items.map((item) => (
          <div key={item.id} className="q-item">
            <div className="q-row">
              <div>
                <span className="q-name">{item.name}</span>{' '}
                <span className="q-meta">
                  · {item.size} · {item.detail}
                </span>
              </div>
              <span
                className={`pill${
                  item.status === 'ready'
                    ? ' ready'
                    : item.status === 'error'
                      ? ' err'
                      : ''
                }`}
              >
                {item.status}
              </span>
            </div>
            <div className="progress">
              <span style={{ width: `${item.progress}%` }} />
            </div>
          </div>
        ))}
      </div>
      </div>
    </div>
  )
}
