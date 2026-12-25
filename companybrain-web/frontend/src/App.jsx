import { useEffect, useState } from 'react'
import CitationModal from './components/common/CitationModal'
import Toast from './components/common/Toast'
import AppShell from './components/layout/AppShell'
import AskPage from './components/pages/AskPage'
import DocumentsPage from './components/pages/DocumentsPage'
import LoginPage from './components/pages/LoginPage'
import OpsPage from './components/pages/OpsPage'
import UploadPage from './components/pages/UploadPage'
import { useSpaRouter } from './hooks/useSpaRouter'
import { useToast } from './hooks/useToast'
import { askQuestion, fetchCurrentUser, logoutUser } from './utils/api'

export default function App() {
  const [currentUser, setCurrentUser] = useState(null)
  const [authChecked, setAuthChecked] = useState(false)
  const [messages, setMessages] = useState([])
  const [asking, setAsking] = useState(false)
  const [lastMeta, setLastMeta] = useState(null)
  const [activeCitation, setActiveCitation] = useState(null)

  const signedIn = Boolean(currentUser)
  const { activeView, navigateToView, navigateToLogin } = useSpaRouter(signedIn)
  const { toast, showToast } = useToast()

  useEffect(() => {
    let active = true
    fetchCurrentUser()
      .then((data) => {
        if (!active) return
        setCurrentUser(data.user || null)
      })
      .catch(() => {
        if (!active) return
        setCurrentUser(null)
      })
      .finally(() => {
        if (active) setAuthChecked(true)
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    function handleKeyDown(e) {
      if (e.key === 'Escape') {
        setActiveCitation(null)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

  function handleAuthSuccess(user, action) {
    setCurrentUser(user)
    setMessages([])
    setLastMeta(null)
    setActiveCitation(null)
    navigateToView('ask')
    showToast(
      action === 'signup'
        ? `Account created for ${user.email}`
        : `Signed in as ${user.email}`,
    )
  }

  async function handleSignOut() {
    try {
      await logoutUser()
    } catch {
      // Ignore logout request errors when clearing local session state
    }
    setCurrentUser(null)
    setMessages([])
    setLastMeta(null)
    setActiveCitation(null)
    navigateToLogin()
    showToast('Signed out')
  }

  async function handleSendMessage(question) {
    const userMsg = { id: `u-${Date.now()}`, role: 'user', text: question }
    setMessages((prev) => [...prev, userMsg])
    setAsking(true)

    try {
      const data = await askQuestion({ question, limit: 5 })
      const assistantMsg = {
        id: `a-${Date.now()}`,
        role: 'assistant',
        text: data.answer,
        refused: Boolean(data.refused),
        citations: data.citations || [],
        meta: data.meta || null,
      }
      setMessages((prev) => [...prev, assistantMsg])
      if (data.meta) {
        setLastMeta(data.meta)
      }
    } catch (err) {
      const errText = err.message || 'Failed to get answer from /ask'
      showToast(errText)
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: 'assistant',
          text: `Error: ${errText}`,
          refused: false,
          citations: [],
        },
      ])
    } finally {
      setAsking(false)
    }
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
            asking={asking}
            lastMeta={lastMeta}
            onSendMessage={handleSendMessage}
            onOpenCitation={setActiveCitation}
          />
        )
    }
  }

  if (!authChecked) {
    return null
  }

  return (
    <>
      {!signedIn ? (
        <LoginPage onAuthSuccess={handleAuthSuccess} />
      ) : (
        <AppShell
          activeView={activeView}
          onNavigate={navigateToView}
          onSignOut={handleSignOut}
          currentUser={currentUser}
        >
          {renderPage()}
        </AppShell>
      )}

      <CitationModal
        citation={activeCitation}
        onClose={() => setActiveCitation(null)}
      />

      <Toast message={toast.message} visible={toast.visible} />
    </>
  )
}
