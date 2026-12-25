import { useState } from 'react'
import logo from '../../assets/Logo.png'
import {
  fetchGoogleAuthStatus,
  getGoogleSignInUrl,
  loginUser,
  signupUser,
} from '../../utils/api'

function GoogleIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M23.49 12.27c0-.79-.07-1.54-.2-2.27H12v4.51h6.47a5.54 5.54 0 0 1-2.4 3.63v3.01h3.88c2.27-2.09 3.54-5.17 3.54-8.88z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.24 0 5.95-1.07 7.94-2.9l-3.88-3.01c-1.07.72-2.44 1.15-4.06 1.15-3.12 0-5.77-2.11-6.72-4.96H1.28v3.1A12 12 0 0 0 12 24z"
      />
      <path
        fill="#FBBC05"
        d="M5.28 14.28A7.2 7.2 0 0 1 4.9 12c0-.79.14-1.56.38-2.28v-3.1H1.28A12 12 0 0 0 0 12c0 1.94.46 3.77 1.28 5.38l4-3.1z"
      />
      <path
        fill="#EA4335"
        d="M12 4.76c1.76 0 3.34.61 4.58 1.8l3.43-3.43C17.95 1.19 15.24 0 12 0 7.31 0 3.25 2.69 1.28 6.62l4 3.1c.95-2.85 3.6-4.96 6.72-4.96z"
      />
    </svg>
  )
}

export default function LoginPage({ onAuthSuccess }) {
  const [mode, setMode] = useState('login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const isSignup = mode === 'signup'

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      const res = isSignup
        ? await signupUser({
            name: name.trim(),
            email: email.trim(),
            password,
          })
        : await loginUser({
            email: email.trim(),
            password,
          })
      onAuthSuccess(res.user, isSignup ? 'signup' : 'login')
    } catch (err) {
      setError(err.message || 'Authentication failed.')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleGoogleClick() {
    setError('')
    setSubmitting(true)
    try {
      const status = await fetchGoogleAuthStatus()
      if (!status.oauth_configured) {
        setError(
          'Google Sign-In is not configured. Set GOOGLE_DRIVE_CLIENT_ID and GOOGLE_DRIVE_CLIENT_SECRET in .env.',
        )
        setSubmitting(false)
        return
      }
      window.location.href = getGoogleSignInUrl()
    } catch (err) {
      setError(err.message || 'Could not reach authentication server.')
      setSubmitting(false)
    }
  }

  function toggleMode(e) {
    e.preventDefault()
    setError('')
    setMode((prev) => (prev === 'login' ? 'signup' : 'login'))
  }

  return (
    <section className="login" aria-label={isSignup ? 'Create account' : 'Sign in'}>
      <div className="login-shell">
        <div className="login-brand">
          <div className="brandmark">
            <img src={logo} alt="Company Brain logo" className="brand-logo" />
            <span>Company Brain</span>
          </div>

          <div className="login-hero">
            <h1>
              Ask your company.
              <br />
              Get cited answers.
            </h1>
            <p>
              Unified knowledge across Drive, uploaded docs, and connected tools.
            </p>
            <div className="login-chips">
              <span className="login-chip">Page citations</span>
              <span className="login-chip">Private ACL</span>
              <span className="login-chip">Hybrid search</span>
            </div>
          </div>
        </div>

        <div className="login-panel">
          <div className="auth-card">
            <div className="auth-head">
              <h2>{isSignup ? 'Create your account' : 'Welcome back'}</h2>
              <p className="sub">
                {isSignup
                  ? 'Start with your own private document index'
                  : 'Sign in to your workspace'}
              </p>
            </div>

            {error && <div className="banner-err">{error}</div>}

            <button
              type="button"
              className="btn full google"
              disabled={submitting}
              onClick={handleGoogleClick}
            >
              <GoogleIcon />
              <span>Continue with Google</span>
            </button>

            <div className="divider">or continue with email</div>

            <form onSubmit={handleSubmit}>
              {isSignup && (
                <div className="field">
                  <label htmlFor="full-name">Full name</label>
                  <input
                    id="full-name"
                    type="text"
                    placeholder="Your name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                </div>
              )}

              <div className="field">
                <label htmlFor="work-email">Work email</label>
                <input
                  id="work-email"
                  type="email"
                  placeholder="sam2026cb@gmail.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>

              <div className="field">
                <div className="field-row">
                  <label htmlFor="work-password">Password</label>
                  <button
                    type="button"
                    className="pw-toggle"
                    onClick={() => setShowPassword((prev) => !prev)}
                  >
                    {showPassword ? 'Hide' : 'Show'}
                  </button>
                </div>
                <input
                  id="work-password"
                  type={showPassword ? 'text' : 'password'}
                  placeholder={isSignup ? 'Minimum 6 characters' : 'Enter your password'}
                  minLength={isSignup ? 6 : undefined}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>

              <button
                type="submit"
                className="btn full login-submit"
                disabled={submitting}
              >
                {submitting
                  ? isSignup
                    ? 'Creating account...'
                    : 'Signing in...'
                  : isSignup
                    ? 'Create account'
                    : 'Sign in'}
              </button>
            </form>

            <p className="fine">
              {isSignup ? 'Already have an account? ' : 'Need an account? '}
              <a href="#" onClick={toggleMode}>
                {isSignup ? 'Sign in' : 'Create one'}
              </a>
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}
