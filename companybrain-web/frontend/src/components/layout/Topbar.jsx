export default function Topbar({ title, subtitle }) {
  return (
    <header className="topbar">
      <div>
        <h1>{title}</h1>
        <p className="cr">{subtitle}</p>
      </div>
      <span className="demo-badge">
        <span className="dot" aria-hidden="true" />
        <span>Demo data</span>
      </span>
    </header>
  )
}
