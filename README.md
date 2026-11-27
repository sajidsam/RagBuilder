<div align="center">
  <img src="./CompanyBrain%20Web/FrontEnd/public/favicon.png" alt="Company Brain Logo" width="84" height="84" />
  <h1>Company Brain</h1>
  <p>
    <strong>Ask your company. Get answers with page-level sources.</strong>
  </p>
  <p>
    <a href="https://company-brain-topaz-one.vercel.app" target="_blank">Live Demo</a>
    ·
    <a href="#screenshots">Screenshots</a>
    ·
    <a href="#getting-started">Getting Started</a>
    ·
    <a href="#project-structure">Project Structure</a>
  </p>
</div>

---

## Overview

**Company Brain** is a workspace interface for querying internal company documents (Drive files, manual uploads, and fixtures) with grounded, page-level citations and retrieval observability.

> **Note:** The current web application in `CompanyBrain Web/FrontEnd` runs as an interactive frontend demo backed by static data (`src/data/demoData.js`). `CompanyBrain Web/BackEnd` is reserved for the upcoming backend and RAG pipeline.

---

## Key Features

- **Demo Authentication (`/login`)** — Split-screen sign-in flow supporting email/password and Google demo login.
- **Conversational Q&A with Citations (`/ask`)** — Interactive chat interface with clickable inline source chips (e.g. *Travel and Expense Policy p.4*, *Finance Approval Matrix p.2*) that open a source-page modal with highlighted bounding boxes, plus a **How this answer was made** retrieval breakdown panel.
- **Document Registry (`/documents`)** — Filterable table of indexed files by name, owner, or type (`PDF`, `XLSX`, `DOCX`, `PDF scan`, `PPTX`), showing page count, source (`drive`, `upload`, `fixture`), update date, and status.
- **Document Upload (`/upload`)** — Drag-and-drop and file-picker upload queue with simulated extraction progress and toast notifications.
- **Operations Dashboard (`/ops`)** — Retrieval quality and latency KPIs (`Hit@5`, `Citation accuracy`, `Refusals correct`, `P50 latency`) alongside a recent questions log.

---

## Screenshots

### 1. Sign In (`/login`)
![Company Brain Login](./README-Images/CB_WEB/screencapture-company-brain-topaz-one-vercel-app-login-2026-11-27-11_43_20.png)

### 2. Ask the Company Brain (`/ask`)
![Company Brain Ask](./README-Images/CB_WEB/screencapture-company-brain-topaz-one-vercel-app-ask-2026-11-27-11_42_39.png)

### 3. Document Registry (`/documents`)
![Company Brain Documents](./README-Images/CB_WEB/screencapture-company-brain-topaz-one-vercel-app-documents-2026-11-27-11_42_54.png)

### 4. Upload a Document (`/upload`)
![Company Brain Upload](./README-Images/CB_WEB/screencapture-company-brain-topaz-one-vercel-app-upload-2026-11-27-11_43_03.png)

### 5. Operations (`/ops`)
![Company Brain Ops](./README-Images/CB_WEB/screencapture-company-brain-topaz-one-vercel-app-ops-2026-11-27-11_43_10.png)

---

## Tech Stack

- **Frontend:** React 19, Vite 8, Tailwind CSS v4 (`@tailwindcss/vite`)
- **Linting:** Oxlint
- **Deployment:** Vercel ([company-brain-topaz-one.vercel.app](https://company-brain-topaz-one.vercel.app))

---

## Project Structure

```text
RagBuilder/
├── CompanyBrain Web/
│   ├── BackEnd/                 # Upcoming backend / RAG API
│   └── FrontEnd/                # React + Vite + Tailwind CSS demo app
│       ├── public/
│       │   └── favicon.png
│       ├── src/
│       │   ├── assets/          # Brand logo (Logo.png)
│       │   ├── components/
│       │   │   ├── common/      # CitationModal, Toast
│       │   │   ├── layout/      # AppShell, Sidebar, Topbar
│       │   │   └── pages/       # LoginPage, AskPage, DocumentsPage, UploadPage, OpsPage
│       │   ├── data/            # Static demo data & citations
│       │   ├── hooks/           # useSpaRouter, useToast
│       │   ├── utils/           # demoResponder
│       │   ├── App.jsx
│       │   ├── index.css
│       │   └── main.jsx
│       ├── index.html
│       ├── package.json
│       └── vite.config.js
└── README-Images/
    ├── CB_RAG/
    └── CB_WEB/                  # Web interface screenshots
```

---

## Getting Started

### Prerequisites

- Node.js (v18+ recommended; built with v22)
- npm

### Run Locally

```bash
cd "CompanyBrain Web/FrontEnd"
npm install
npm run dev
```

### Available Scripts

Inside `CompanyBrain Web/FrontEnd`:

| Command | Description |
| --- | --- |
| `npm run dev` | Start the Vite development server |
| `npm run build` | Build the production bundle into `dist/` |
| `npm run preview` | Preview the production build locally |
| `npm run lint` | Run `oxlint` across the frontend source |
