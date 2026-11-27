import { KPIS, RECENT_QUESTIONS } from '../../data/demoData'

export default function OpsPage() {
  return (
    <>
      <div className="kpis">
        {KPIS.map((kpi) => (
          <div
            key={kpi.label}
            className={`card kpi${kpi.good ? ' good' : ''}`}
          >
            <div className="lbl">{kpi.label}</div>
            <div className="val">{kpi.value}</div>
            <div className="note">{kpi.note}</div>
          </div>
        ))}
      </div>

      <div className="card pad logs">
        <div className="logs-head">
          <strong>Recent questions</strong>
          <span className="pill">429 errors: 0</span>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Question</th>
                <th>Top document</th>
                <th>Citations</th>
                <th>Latency</th>
                <th>Tokens</th>
              </tr>
            </thead>
            <tbody>
              {RECENT_QUESTIONS.map((row) => (
                <tr key={`${row.time}-${row.question}`}>
                  <td>{row.time}</td>
                  <td>{row.question}</td>
                  <td>{row.topDoc}</td>
                  <td>{row.citations}</td>
                  <td>{row.latency}</td>
                  <td>{row.tokens}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  )
}
