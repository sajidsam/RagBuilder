import { useEffect, useState } from 'react'

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export default function UploadPage({ onNotify }) {
  const [dragging, setDragging] = useState(false)
  const [items, setItems] = useState([])

  useEffect(() => {
    const timers = items
      .filter((item) => item.progress < 100)
      .map((item) =>
        setTimeout(() => {
          setItems((prev) =>
            prev.map((entry) =>
              entry.id === item.id
                ? { ...entry, progress: 100, status: 'ready' }
                : entry,
            ),
          )
        }, 700),
      )
    return () => timers.forEach(clearTimeout)
  }, [items])

  function enqueueFiles(fileList) {
    const picked = Array.from(fileList || [])
    if (picked.length === 0) return

    const next = picked.map((file, index) => ({
      id: `${Date.now()}-${index}-${file.name}`,
      name: file.name,
      size: formatBytes(file.size),
      progress: 35,
      status: 'extracting',
    }))

    setItems((prev) => [...next, ...prev])
    onNotify?.(`Queued ${picked.length} file${picked.length > 1 ? 's' : ''} (demo)`)
  }

  function handleDrop(e) {
    e.preventDefault()
    setDragging(false)
    enqueueFiles(e.dataTransfer.files)
  }

  return (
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
          tables, and page data.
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
        Uploads go through the same checksum test as Drive files. A file that is
        already indexed does not make a duplicate.
      </p>

      <div className={`queue${items.length === 0 ? ' hidden' : ''}`}>
        {items.map((item) => (
          <div key={item.id} className="q-item">
            <div className="q-row">
              <div>
                <span className="q-name">{item.name}</span>{' '}
                <span className="q-meta">· {item.size}</span>
              </div>
              <span
                className={`pill${item.status === 'ready' ? ' ready' : ''}`}
              >
                {item.status === 'ready' ? 'ready' : 'extracting'}
              </span>
            </div>
            <div className="progress">
              <span style={{ width: `${item.progress}%` }} />
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
