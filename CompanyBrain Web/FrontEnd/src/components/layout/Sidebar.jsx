import logo from '../../assets/Logo.png'

const NAV_ITEMS = [
  { id: 'ask', label: 'Ask' },
  { id: 'docs', label: 'Documents' },
  { id: 'upload', label: 'Upload' },
  { id: 'ops', label: 'Ops' },
]

export default function Sidebar({ activeView, onNavigate, onReset }) {
  return (
    <aside className="side">
      <div className="brandmark">
        <img src={logo} alt="Company Brain logo" className="brand-logo" />
        <span>Company Brain</span>
      </div>

      {NAV_ITEMS.map((item) => (
        <button
          key={item.id}
          type="button"
          className={`nav-btn${activeView === item.id ? ' active' : ''}`}
          onClick={() => onNavigate(item.id)}
        >
          {item.label}
        </button>
      ))}

      <div className="side-sep" />

      <button type="button" className="nav-btn" onClick={onReset}>
        Reset demo
      </button>

      <div className="spacer" />

      <div className="user-chip">
        <div className="avatar">SI</div>
        <div>
          <div className="user-name">Sajidul Islam</div>
          <div className="user-role">User · Northwind Labs</div>
        </div>
      </div>
    </aside>
  )
}
