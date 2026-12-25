import { VIEW_HEADERS } from '../../data/demoData'
import Sidebar from './Sidebar'
import Topbar from './Topbar'

export default function AppShell({
  activeView,
  onNavigate,
  onSignOut,
  currentUser,
  children,
}) {
  const header = VIEW_HEADERS[activeView] || VIEW_HEADERS.ask

  return (
    <div className="app">
      <Sidebar
        activeView={activeView}
        onNavigate={onNavigate}
        onSignOut={onSignOut}
        currentUser={currentUser}
      />

      <main className="main">
        <Topbar title={header.title} subtitle={header.subtitle} />
        {children}
      </main>
    </div>
  )
}
