import { useEffect, useRef, useState } from 'react'
import logo from '../../assets/Logo.png'
import { SOURCE_PILLS } from '../../data/demoData'

const STARTER_QUESTIONS = [
  'What is the reimbursement limit for international travel?',
  'Which vendor was rejected in Q3 2026 and why?',
  'What is the monthly rent and security deposit in the office lease?',
  'What is our parental leave policy in Japan?',
]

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

export default function AskPage({
  messages,
  asking,
  lastMeta,
  onSendMessage,
  onOpenCitation,
}) {
  const [draft, setDraft] = useState('')
  const threadRef = useRef(null)

  useEffect(() => {
    const el = threadRef.current
    if (el) {
      el.scrollTop = el.scrollHeight
    }
  }, [messages, asking])

  function handleSubmit(e) {
    e.preventDefault()
    const trimmed = draft.trim()
    if (!trimmed || asking) return
    onSendMessage(trimmed)
    setDraft('')
  }

  const latestAssistant = [...messages]
    .reverse()
    .find((m) => m.role === 'assistant')
  const citedDocsCount = latestAssistant?.citations
    ? new Set(latestAssistant.citations.map((c) => c.doc_id)).size
    : 0

  const pipelineRows = lastMeta
    ? [
        [
          'Retrieval',
          `${lastMeta.vector_count ?? 0} dense + ${lastMeta.keyword_count ?? 0} keyword`,
        ],
        ['Fusion', lastMeta.fusion || 'RRF'],
        [
          'Chunks used',
          `${lastMeta.chunks_cited ?? 0} of ${lastMeta.chunks_retrieved ?? 0}`,
        ],
        ['Permission', lastMeta.owner_filter || 'all'],
        ['Model', lastMeta.model || '-'],
        [
          'Latency',
          typeof lastMeta.latency_ms === 'number'
            ? `${(lastMeta.latency_ms / 1000).toFixed(2)} s`
            : '-',
        ],
      ]
    : [
        ['Retrieval', 'Qdrant + Postgres FTS'],
        ['Fusion', 'RRF, top 5'],
        ['Grounding', 'Strict context-only'],
        ['Citations', 'Verified chunk + page'],
        ['Provider', 'Gemini'],
        ['Status', 'Ready'],
      ]

  return (
    <div className="ask-grid">
      <div className="card chat">
        <div className="chat-head">
          <span>Conversation</span>
          <span>
            {latestAssistant
              ? `${citedDocsCount} source ${citedDocsCount === 1 ? 'document' : 'documents'} cited`
              : 'Live RAG · Hybrid Search (RRF)'}
          </span>
        </div>

        <div className="thread" ref={threadRef}>
          {messages.length === 0 && (
            <div className="msg">
              <div className="msg-avatar cb" aria-hidden="true">
                <img src={logo} alt="CB" className="msg-avatar-img" />
              </div>
              <div className="msg-content">
                <div className="who">CB</div>
                <div className="bubble">
                  <div className="msg-text">
                    Ask a question about your indexed company documents. Answers are grounded in retrieved chunks with clickable page citations.
                  </div>
                  <div className="starter-prompts">
                    {STARTER_QUESTIONS.map((q) => (
                      <button
                        key={q}
                        type="button"
                        className="starter-chip"
                        disabled={asking}
                        onClick={() => onSendMessage(q)}
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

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
                    {msg.refused && (
                      <div className="refused-badge">Refused · Insufficient source context</div>
                    )}
                    <div className="msg-text">{msg.text}</div>

                    {msg.citations && msg.citations.length > 0 && (
                      <div className="cites">
                        {msg.citations.map((cite) => (
                          <button
                            key={`${cite.chunk_id || cite.doc_id}-${cite.num}`}
                            type="button"
                            className="cite"
                            onClick={() => onOpenCitation(cite)}
                          >
                            <span className="cite-num">{cite.num}</span>
                            <span>{cite.title || cite.doc}</span>
                            <span className="pg">p.{cite.page}</span>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )
          })}

          {asking && (
            <div className="msg">
              <div className="msg-avatar cb" aria-hidden="true">
                <img src={logo} alt="CB" className="msg-avatar-img" />
              </div>
              <div className="msg-content">
                <div className="who">CB</div>
                <div className="bubble typing-bubble">
                  Searching chunks and generating cited answer...
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="hint">
          Press <kbd className="kbd">Enter</kbd> to send. Click any citation chip to inspect the exact source page and passage.
        </div>

        <form className="composer" onSubmit={handleSubmit}>
          <input
            type="text"
            aria-label="Question"
            placeholder="Ask about policies, budgets, leases, or project notes..."
            value={draft}
            disabled={asking}
            onChange={(e) => setDraft(e.target.value)}
          />
          <button type="submit" className="btn" disabled={asking || !draft.trim()}>
            {asking ? 'Asking...' : 'Send'}
          </button>
        </form>
      </div>

      <aside className="card pad side-card">
        <h3>How this answer was made</h3>
        <p>
          {lastMeta
            ? 'Live retrieval and generation metadata.'
            : 'Pipeline details update after your first question.'}
        </p>
        <ul className="mini-list">
          {pipelineRows.map(([label, value]) => (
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
