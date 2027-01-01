import { useEffect, useState } from 'react'
import { fetchOpsSummary } from '../../utils/api'

function formatTime(value) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return date.toLocaleString()
}

export default function OpsPage() {
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchOpsSummary(50)
      .then((data) => {
        if (!active) return
        setSummary(data)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err.message || 'Could not load ops logs')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const total = summary?.total_questions ?? 0
  const p50 = summary ? `${Math.round(summary.p50_latency_ms || 0)} ms` : '-'
  const avgTokens = summary ? String(Math.round(summary.avg_tokens || 0)) : '-'
  const missingCites = summary?.missing_citation_count ?? 0
  const total429 = summary?.total_429_count ?? 0
  const recent = summary?.recent_questions || []
  const providers = summary?.providers || []

  return (
    <div className="page-inner">
      {error && <div className="banner-err">{error}</div>}

      <div className="kpis">
        <div className="card kpi">
          <div className="lbl">Questions (last 50)</div>
          <div className="val">{loading ? '...' : total}</div>
          <div className="note">Logged in PostgreSQL</div>
        </div>
        <div className="card kpi">
          <div className="lbl">P50 latency</div>
          <div className="val">{loading ? '...' : p50}</div>
          <div className="note">Median /ask response time</div>
        </div>
        <div className="card kpi">
          <div className="lbl">Avg tokens / Q</div>
          <div className="val">{loading ? '...' : avgTokens}</div>
          <div className="note">Mean input + output tokens</div>
        </div>
        <div className={`card kpi${missingCites === 0 ? ' good' : ''}`}>
          <div className="lbl">Missing citations</div>
          <div className="val">{loading ? '...' : missingCites}</div>
          <div className="note">Non-refusal answers without citations</div>
        </div>
      </div>

      {providers.length > 0 && (
        <div className="card pad logs" style={{ marginBottom: 16 }}>
          <div className="logs-head">
            <strong>Provider usage</strong>
            <span className="pill">429 errors: {total429}</span>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Provider</th>
                  <th>API calls</th>
                  <th>429 hits</th>
                  <th>Errors</th>
                </tr>
              </thead>
              <tbody>
                {providers.map((p) => (
                  <tr key={p.provider}>
                    <td>{p.provider}</td>
                    <td>{p.api_calls}</td>
                    <td>{p.rate_limit_429}</td>
                    <td>{p.error_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="card pad logs">
        <div className="logs-head">
          <strong>Recent questions</strong>
          <span className="pill">429 errors: {total429}</span>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Question</th>
                <th>Provider</th>
                <th>Retrieved</th>
                <th>Citations</th>
                <th>Latency</th>
                <th>Tokens</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {!loading && recent.length === 0 && (
                <tr>
                  <td colSpan={8} style={{ color: 'var(--muted)', textAlign: 'center', padding: 20 }}>
                    No questions logged yet. Ask a question in the Ask tab to populate logs.
                  </td>
                </tr>
              )}
              {recent.map((row) => (
                <tr key={row.trace_id}>
                  <td>{formatTime(row.created_at)}</td>
                  <td>{row.question}</td>
                  <td>{row.provider || '-'}</td>
                  <td>{row.retrieval_count ?? 0}</td>
                  <td>{row.citation_count ?? 0}</td>
                  <td>{`${Math.round(row.latency_ms || 0)} ms`}</td>
                  <td>{row.token_count ?? 0}</td>
                  <td>
                    {row.error_code ? (
                      <span className="pill err">{row.error_code}</span>
                    ) : row.refused ? (
                      <span className="pill">refused</span>
                    ) : (
                      <span className="pill ready">ok</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
