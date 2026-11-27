export const CITATIONS = {
  travel: {
    id: 'travel',
    num: 1,
    title: 'Travel and Expense Policy',
    page: 4,
    docId: 'travel-policy-2025',
    chunk: 17,
    highlightedRowIndex: 0,
    rows: [
      ['Europe', 'USD 1,200', 'Manager + Finance'],
      ['Asia-Pacific', 'USD 1,400', 'Manager + Finance'],
      ['Americas', 'USD 1,100', 'Manager'],
    ],
  },
  matrix: {
    id: 'matrix',
    num: 2,
    title: 'Finance Approval Matrix',
    page: 2,
    docId: 'finance-matrix-2025',
    chunk: 4,
    highlightedRowIndex: 1,
    rows: [
      ['Budget owner', 'VP Finance', '> USD 50k'],
      ['Vendor spend', 'CFO', '> USD 100k'],
      ['Travel', 'Manager', 'Any amount'],
    ],
  },
}

export const INITIAL_MESSAGES = [
  {
    id: 'm1',
    role: 'user',
    text: 'What is the reimbursement limit for international travel?',
  },
  {
    id: 'm2',
    role: 'assistant',
    parts: [
      { type: 'text', value: 'The limit is ' },
      { type: 'strong', value: 'USD 1,200 per trip' },
      {
        type: 'text',
        value:
          ' for international travel. A trip above this limit needs approval from your manager and the finance team before booking. Receipts are required within 14 days.',
      },
    ],
    citations: ['travel', 'matrix'],
  },
]

export const ANSWER_PIPELINE = [
  ['Retrieval', 'dense + keyword'],
  ['Fusion', 'RRF, top 5'],
  ['Rerank', 'on'],
  ['Chunks used', '3 of 5'],
  ['Permission', 'owner only'],
  ['Latency', '1.4 s'],
  ['Tokens', '2,140'],
]

export const SOURCE_PILLS = [
  { label: 'Drive', variant: 'drive' },
  { label: 'Upload', variant: 'upload' },
  { label: 'Fixture', variant: 'fixture' },
]

export const DOCUMENTS = [
  {
    name: 'Travel and Expense Policy',
    type: 'PDF',
    pages: 12,
    owner: 'Sajidul Islam',
    source: 'drive',
    updated: '2025-03-04',
    status: 'ready',
  },
  {
    name: 'Finance Approval Matrix',
    type: 'XLSX',
    pages: 3,
    owner: 'Sajidul Islam',
    source: 'drive',
    updated: '2025-02-18',
    status: 'ready',
  },
  {
    name: 'Q3 Vendor Review',
    type: 'DOCX',
    pages: 9,
    owner: 'Sajidul Islam',
    source: 'upload',
    updated: '2025-04-02',
    status: 'ready',
  },
  {
    name: 'Onboarding Guide',
    type: 'PDF',
    pages: 22,
    owner: 'Sajidul Islam',
    source: 'fixture',
    updated: '2025-01-11',
    status: 'ready',
  },
  {
    name: 'Security Policy 2025',
    type: 'PDF',
    pages: 31,
    owner: 'Sajidul Islam',
    source: 'drive',
    updated: '2025-04-21',
    status: 'ready',
  },
  {
    name: 'Team Offsite Notes',
    type: 'DOCX',
    pages: 5,
    owner: 'Sajidul Islam',
    source: 'upload',
    updated: '2025-05-06',
    status: 'ready',
  },
  {
    name: 'Scanned Invoice Batch',
    type: 'PDF scan',
    pages: 8,
    owner: 'Sajidul Islam',
    source: 'upload',
    updated: '2025-05-09',
    status: 'ready',
  },
  {
    name: 'Deck: Platform Roadmap',
    type: 'PPTX',
    pages: 18,
    owner: 'Sajidul Islam',
    source: 'drive',
    updated: '2025-05-12',
    status: 'ready',
  },
]

export const KPIS = [
  { label: 'Hit@5', value: '82%', note: 'target 70%', good: true },
  { label: 'Citation accuracy', value: '91%', note: 'target 80%', good: true },
  { label: 'Refusals correct', value: '3/3', note: 'no false refusals', good: true },
  { label: 'P50 latency', value: '1.4 s', note: '12 questions sampled', good: false },
]

export const RECENT_QUESTIONS = [
  {
    time: '09:41',
    question: 'Reimbursement limit for international travel?',
    topDoc: 'Travel and Expense Policy',
    citations: 2,
    latency: '1.3 s',
    tokens: '2,140',
  },
  {
    time: '09:38',
    question: 'Who approved the Q3 vendor budget?',
    topDoc: 'Q3 Vendor Review',
    citations: 1,
    latency: '1.6 s',
    tokens: '2,480',
  },
  {
    time: '09:35',
    question: 'What is the parental leave policy in Japan?',
    topDoc: '—',
    citations: 0,
    latency: '0.9 s',
    tokens: '610',
  },
  {
    time: '09:31',
    question: 'Show the security incident steps for lost laptops',
    topDoc: 'Security Policy 2025',
    citations: 3,
    latency: '1.9 s',
    tokens: '2,910',
  },
  {
    time: '09:28',
    question: 'Which vendors are on the approved list?',
    topDoc: 'Finance Approval Matrix',
    citations: 1,
    latency: '1.2 s',
    tokens: '1,720',
  },
]

export const VIEW_HEADERS = {
  ask: {
    title: 'Ask the company brain',
    subtitle: 'Answers use only your documents, with page-level citations.',
  },
  docs: {
    title: 'Document registry',
    subtitle: 'Every indexed file, its source, and its status.',
  },
  upload: {
    title: 'Upload a document',
    subtitle: 'Same pipeline as Drive: extract, chunk, deduplicate, index.',
  },
  ops: {
    title: 'Operations',
    subtitle: 'Retrieval quality, latency, and provider health.',
  },
}
