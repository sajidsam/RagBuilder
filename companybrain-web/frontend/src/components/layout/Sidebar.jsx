import logo from '../../assets/Logo.png'

const NAV_ITEMS = [
  { id: 'ask', label: 'Ask' },
  { id: 'docs', label: 'Documents' },
  { id: 'upload', label: 'Upload' },
  { id: 'ops', label: 'Ops' },
]

function getInitials(user) {
  const source = (user?.name || user?.email || 'CB').trim()
  const parts = source.split(/[\s.@_-]+/).filter(Boolean)
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase()
  }
  return source.slice(0, 2).toUpperCase()
}

export default function Sidebar({ activeView, onNavigate, onSignOut, currentUser }) {
  const displayName = currentUser?.name || currentUser?.email || 'User'
  const displayEmail = currentUser?.email || ''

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

      <button type="button" className="nav-btn" onClick={onSignOut}>
        Sign out
      </button>

      <div className="spacer" />

      <div className="user-chip">
        <div className="avatar">{getInitials(currentUser)}</div>
        <div>
          <div className="user-name">{displayName}</div>
          <div className="user-role">{displayEmail}</div>
        </div>
      </div>
    </aside>
  )
}
