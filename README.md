# Thadayam AI — Agentic Honeypot for Tracing Cybercrime Leads

**Team:** Yaazhi Techies  
**Problem Statement:** Agentic AI-Powered Interactive Honeypots for Cybercrime Suspect Identification and Profiling  
**Tagline:** *From Chat to Clarity*

Thadayam AI is a full-stack cybercrime investigation dashboard and multi-agent AI honeypot platform. It connects authorized communication accounts, engages adaptively across messaging platforms and differently structured authorized e-commerce test websites, extracts and links clues (`seen`, `stated`, `inferred`) across **English, Tamil, and Tanglish**, preserves immutable SHA-256 evidence records, and exports investigator-ready **PDF, CSV, XLSX, and JSON** reports.

> **Safety & Lead Disclaimer:** Shared identifiers and AI classifications are **investigative leads to verify**, never conclusive proof that multiple accounts belong to the same individual. The system never solicits OTPs/passwords, never expands to unapproved accounts, and immediately stops upon detecting CAPTCHAs or login walls.

---

## Architecture

```mermaid
flowchart TD
    UI["React Investigation Dashboard\n(Vite + Tailwind + React Flow + Recharts)"] -->|REST + WebSockets| API["FastAPI Backend\n(JWT + RBAC + MFA + AES-256-GCM)"]
    API --> LG["LangGraph Multi-Agent Orchestrator"]
    LG --> A1["Information Extraction Agent\n(EN / Tamil / Tanglish + QR)"]
    LG --> A2["Scam & Behaviour Agent\n(MO Classification)"]
    LG --> A3["Intelligence Correlation Agent\n(Exact + Weak + Contradictions)"]
    LG --> A4["Conversation Management Agent\n(Why this question? + Safety Gates)"]
    LG --> A5["Profiling & Evidence Verification Agents"]
    API --> DB[("PostgreSQL / SQLite\nImmutable Messages + SHA-256 Audit Chain")]
    API --> CON["Extensible Connector Layer (BaseConnector)"]
    CON --> TG["Telegram Bot API"]
    CON --> META["WhatsApp / Messenger / Instagram Graph APIs"]
    CON --> X["X API v2 DM"]
    CON --> EC["Adaptive Playwright E-Commerce Agent"]
    EC --> SITES["Authorized Test Sites A & B\n+ Protected CAPTCHA Demo"]
    API --> EXP["Reporting Agent\nPDF / CSV / XLSX / JSON Bundle"]
```

## Implemented Modules (All 18 Feature Areas)

1. **Case Management** — Unique case references, suspect leads, objectives, engagement scope & turn limits, approval gate.
2. **Multi-Platform Integration** — Official connectors for Telegram, WhatsApp, Instagram DM, Facebook Messenger, X (Twitter), plus honest status reporting (`Connected`, `Missing Credentials`, `Pending Approval`, `Restricted`, `Error`, `Simulated`).
3. **Intelligent E-Commerce Agent** — Layout-independent Playwright/DOM adaptive agent tested on two distinct storefronts (`QuickDeals Mart` & `NovaBazaar Direct`) plus automatic CAPTCHA/auth halt.
4. **Agentic AI Conversation** — Context-aware, non-repetitive clue-driven follow-ups in English, Tamil, and Tanglish.
5. **Multi-Agent AI Architecture** — Orchestrated via **LangGraph `StateGraph`** with per-agent latency tracing.
6. **Advanced Information Extraction** — 14 identifier categories (UPI, phone, email, bank/IFSC, crypto wallets, URLs/domains, handles, names, locations, orgs, schemes) labeled `seen`, `stated`, or `inferred`, linked to source message IDs & QR payloads.
7. **Cross-Platform Correlation** — Exact identifier matches, cross-case matches, fuzzy handle similarity, cross-lingual narrative similarity, and contradiction detection.
8. **Scam Classification & Behaviour Analysis** — 6+ fraud categories and behavioural indicators (urgency, upfront fee, platform switching, OTP alerts) with source citations.
9. **Explainable AI ("Why this question?")** — Shows gap identified, contradiction detected, triggering source message, safety check matrix, and investigator feedback.
10. **Unified Investigation Dashboard** — Dark slate command center with KPIs, charts, filters, and live alert feed.
11. **Investigator Control** — Approve, Pause, Resume, Manual Takeover, Terminate, AI approval gate before send.
12. **Account Profiling** — Structured evidence-linked profiles with unresolved questions and investigator review status.
13. **Evidence Preservation & Integrity** — Immutable original message table separated from annotations, per-message SHA-256, tamper-evident hash-chained `AuditLog`.
14. **Investigation Reports & Export** — Evidence-linked **PDF** (ReportLab), **CSV**, multi-sheet **XLSX** (openpyxl), and **JSON Evidence Bundle** with SHA-256 hash verification.
15. **Multilingual AI** — English, Tamil (`தமிழ்`), and Tanglish detection, canonicalization, cross-lingual similarity, and matching-language replies.
16. **Real-Time Alerts** — WebSockets + alert inbox for new indicators, correlations, contradictions, pending approvals, security events, and integration failures.
17. **Security & Privacy** — JWT + RBAC (`admin`, `investigator`, `reviewer`, `viewer`), RFC 6238 TOTP MFA, AES-256-GCM credential encryption, local-only AI policy (`ALLOW_THIRD_PARTY_AI=false`), domain allow-list, retention window.
18. **AI Performance & Testing** — Built-in labelled multilingual benchmark measuring Precision, Recall, F1, Scam Accuracy, FP/FN rates, latency, and EN/TA/Tanglish breakdown.

## Quickstart (Local)

```powershell
# 1. Start Authorized E-Commerce Test Sites (Port 8100)
backend\.venv\Scripts\uvicorn.exe test_ecommerce_sites.server:app --host 127.0.0.1 --port 8100

# 2. Start Backend API (Port 8000) — auto-seeds demo case CYB-2026-YT001
cd backend
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

# 3. Start React Dashboard (Port 5173)
npm --prefix frontend run dev
```

Or with Docker Compose (includes **PostgreSQL 16**):
```bash
cp .env.example .env
docker compose up --build
```

## Demo RBAC Accounts (Authorized Test Environment)

| Role | Username | Password |
| :--- | :--- | :--- |
| Admin | `admin` | `Admin@123` |
| Investigator | `investigator` | `Investigate@123` |
| Reviewer | `reviewer` | `Review@123` |

## Documentation

- [docs/PLATFORM_CONNECTORS.md](docs/PLATFORM_CONNECTORS.md) — APIs, permissions, webhooks, known limitations
- [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) — Step-by-step live hackathon demonstration script
- API Swagger Docs — `http://127.0.0.1:8000/docs`
