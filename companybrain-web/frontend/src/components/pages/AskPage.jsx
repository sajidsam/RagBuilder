import { useState } from 'react'
import logo from '../../assets/Logo.png'
import { ANSWER_PIPELINE, CITATIONS, SOURCE_PILLS } from '../../data/demoData'

function UserIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M12 12a4.25 4.25 0 1 0 0-8.5 4.25 4.25 0 0 0 0 8.5ZM4.5 20.25c0-3.45 3.36-5.75 7.5-5.75s7.5 2.3 7.5 5.75"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

export default function AskPage({ messages, onSendMessage, onOpenCitation }) {
  const [draft, setDraft] = useState('')

  function handleSubmit(e) {
    e.preventDefault()
    const trimmed = draft.trim()
    if (!trimmed) return
    onSendMessage(trimmed)
    setDraft('')
  }

  return (
    <div className="ask-grid">
      <div className="card chat">
        <div className="chat-head">
          <span>Conversation</span>
          <span>3 documents in this answer</span>
        </div>

        <div className="thread">
          {messages.map((msg) => {
            const isUser = msg.role === 'user'
            return (
              <div
                key={msg.id}
                className={`msg${isUser ? ' user' : ''}`}
              >
                <div className={`msg-avatar${isUser ? ' user' : ' cb'}`} aria-hidden="true">
                  {isUser ? (
                    <UserIcon />
                  ) : (
                    <img src={logo} alt="CB" className="msg-avatar-img" />
                  )}
                </div>

                <div className="msg-content">
                  <div className="who">{isUser ? 'You' : 'CB'}</div>
                  <div className="bubble">
                    {msg.parts
                      ? msg.parts.map((part, idx) =>
                          part.type === 'strong' ? (
                            <strong key={idx}>{part.value}</strong>
                          ) : (
                            <span key={idx}>{part.value}</span>
                          ),
                        )
                      : msg.text}

                    {msg.citations && msg.citations.length > 0 && (
                      <div className="cites">
                        {msg.citations.map((citeId) => {
                          const cite = CITATIONS[citeId]
                          return (
                            <button
                              key={cite.id}
                              type="button"
                              className="cite"
                              onClick={() => onOpenCitation(cite.id)}
                            >
                              <span className="cite-num">{cite.num}</span>
                              <span>{cite.title}</span>
                              <span className="pg">p.{cite.page}</span>
                            </button>
                          )
                        })}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )
          })}
        </div>

        <div className="hint">
          Press <kbd className="kbd">Enter</kbd> to send. Citations open the
          source page with a highlighted box.
        </div>

        <form className="composer" onSubmit={handleSubmit}>
          <input
            type="text"
            aria-label="Question"
            placeholder="Ask about policies, budgets, or project notes..."
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <button type="submit" className="btn">
            Send
          </button>
        </form>
      </div>

      <aside className="card pad side-card">
        <h3>How this answer was made</h3>
        <p>Short version for the walkthrough.</p>
        <ul className="mini-list">
          {ANSWER_PIPELINE.map(([label, value]) => (
            <li key={label}>
              <span>{label}</span>
              <span>{value}</span>
            </li>
          ))}
        </ul>

        <div className="pill-row">
          {SOURCE_PILLS.map((pill) => (
            <span key={pill.label} className={`pill ${pill.variant}`}>
              {pill.label}
            </span>
          ))}
        </div>
      </aside>
    </div>
  )
}
