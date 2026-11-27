import { useState } from 'react'
import { ANSWER_PIPELINE, CITATIONS, SOURCE_PILLS } from '../../data/demoData'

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
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`msg${msg.role === 'user' ? ' user' : ''}`}
            >
              <div className="who">
                {msg.role === 'user' ? 'You' : 'Company brain'}
              </div>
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
          ))}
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
