import { useEffect, useState } from 'react'
import CitationModal from './components/common/CitationModal'
import Toast from './components/common/Toast'
import AppShell from './components/layout/AppShell'
import AskPage from './components/pages/AskPage'
import DocumentsPage from './components/pages/DocumentsPage'
import LoginPage from './components/pages/LoginPage'
import OpsPage from './components/pages/OpsPage'
import UploadPage from './components/pages/UploadPage'
import { CITATIONS, INITIAL_MESSAGES } from './data/demoData'
import { useSpaRouter } from './hooks/useSpaRouter'
import { useToast } from './hooks/useToast'
import { buildDemoReply } from './utils/demoResponder'

export default function App() {
  const [signedIn, setSignedIn] = useState(false)
  const [messages, setMessages] = useState(INITIAL_MESSAGES)
  const [activeCitationId, setActiveCitationId] = useState(null)

  const { activeView, navigateToView, navigateToLogin } = useSpaRouter(signedIn)
  const { toast, showToast } = useToast()

  useEffect(() => {
    function handleKeyDown(e) {
      if (e.key === 'Escape') {
        setActiveCitationId(null)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

  function handleEmailSignIn(email) {
    setSignedIn(true)
    navigateToView('ask')
    showToast(`Signed in as ${email}`)
  }

  function handleGoogleSignIn() {
    setSignedIn(true)
    navigateToView('ask')
    showToast('Signed in with Google (demo)')
  }

  function handleResetDemo() {
    setSignedIn(false)
    setMessages(INITIAL_MESSAGES)
    setActiveCitationId(null)
    navigateToLogin()
    showToast('Demo reset')
  }

  function handleSendMessage(question) {
    const userMsg = { id: `u-${Date.now()}`, role: 'user', text: question }
    setMessages((prev) => [...prev, userMsg, buildDemoReply(question)])
  }

  function renderPage() {
    switch (activeView) {
      case 'docs':
        return <DocumentsPage onNotify={showToast} />
      case 'upload':
        return <UploadPage onNotify={showToast} />
      case 'ops':
        return <OpsPage />
      case 'ask':
      default:
        return (
          <AskPage
            messages={messages}
            onSendMessage={handleSendMessage}
            onOpenCitation={setActiveCitationId}
          />
        )
    }
  }

  return (
    <>
      {!signedIn ? (
        <LoginPage
          onEmailSignIn={handleEmailSignIn}
          onGoogleSignIn={handleGoogleSignIn}
        />
      ) : (
        <AppShell
          activeView={activeView}
          onNavigate={navigateToView}
          onReset={handleResetDemo}
        >
          {renderPage()}
        </AppShell>
      )}

      <CitationModal
        citation={activeCitationId ? CITATIONS[activeCitationId] : null}
        onClose={() => setActiveCitationId(null)}
      />

      <Toast message={toast.message} visible={toast.visible} />
    </>
  )
}
