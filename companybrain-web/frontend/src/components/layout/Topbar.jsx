export default function Topbar({ title, subtitle }) {
  return (
    <header className="topbar">
      <div>
        <h1>{title}</h1>
        <p className="cr">{subtitle}</p>
      </div>
    </header>
  )
}
