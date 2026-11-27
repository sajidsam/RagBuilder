export function buildDemoReply(question) {
  const q = question.toLowerCase()
  const shouldRefuse =
    q.includes('parental') ||
    q.includes('japan') ||
    q.includes('leave') ||
    q.includes('salary') ||
    q.includes('holiday') ||
    q.includes('weather')

  if (shouldRefuse) {
    return {
      id: `a-${Date.now()}`,
      role: 'assistant',
      text: 'I do not have a document about that topic, so I cannot answer. Try a different question.',
      citations: [],
    }
  }

  return {
    id: `a-${Date.now()}`,
    role: 'assistant',
    text: 'The policy sets a limit of USD 1,200 per trip for international travel. Requests above the limit need approval from your manager and the finance team. Keep the receipts for 14 days.',
    citations: ['travel', 'matrix'],
  }
}
