import { useState } from 'react'
import logo from '../../assets/Logo.png'

export default function LoginPage({ onEmailSignIn, onGoogleSignIn }) {
  const [email, setEmail] = useState('sam@northwind.example')
  const [password, setPassword] = useState('demo-password')

  function handleSubmit(e) {
    e.preventDefault()
    onEmailSignIn(email.trim() || 'sam@northwind.example')
  }

  return (
    <section className="login" aria-label="Sign in">
      <div className="login-brand">
        <div className="brandmark">
          <img src={logo} alt="Company Brain logo" className="brand-logo" />
          <span>Company Brain</span>
        </div>

        <div>
          <h1>
            Ask your company.
            <br />
            Get answers with sources.
          </h1>
          <p>
            One index across Drive, uploads, and connected tools. Every answer
            links to the exact page.
          </p>
          <ul className="login-points">
            <li>Document registry with page-level citations</li>
            <li>Your documents stay separate from other users</li>
            <li>MCP tools for search and external systems</li>
          </ul>
        </div>

        <div className="login-foot">Demo interface · static data · no backend</div>
      </div>

      <div className="login-panel">
        <div className="auth-card">
          <h2>Sign in</h2>
          <p className="sub">Use your work account to open the company brain.</p>

          <form onSubmit={handleSubmit}>
            <div className="field">
              <label htmlFor="work-email">Work email</label>
              <input
                id="work-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <label htmlFor="work-password">Password</label>
              <input
                id="work-password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            <button type="submit" className="btn full">
              Continue
            </button>
          </form>

          <div className="divider">or</div>

          <button
            type="button"
            className="btn full google"
            onClick={onGoogleSignIn}
          >
            <span className="g-dot" aria-hidden="true" />
            <span>Continue with Google</span>
          </button>

          <p className="fine">
            No account?{' '}
            <a href="#" onClick={(e) => e.preventDefault()}>
              Create one
            </a>{' '}
            · Demo accepts any values
          </p>
        </div>
      </div>
    </section>
  )
}
