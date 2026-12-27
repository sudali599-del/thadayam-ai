# Thadayam AI — Hackathon Live Demonstration Guide

> **Safety Reminder:** All accounts, phone numbers, websites, and payment IDs (`demo.hrpay@okaxis`) in this demo are **100% fictional** and use consenting test accounts only.

## 1. Starting the Local Stack (3 Terminals)

**Terminal 1 — Authorized E-Commerce Test Websites (Sites A & B + Safety Gate)**
```powershell
backend\.venv\Scripts\uvicorn.exe test_ecommerce_sites.server:app --host 127.0.0.1 --port 8100
```

**Terminal 2 — FastAPI Backend & LangGraph Multi-Agent Orchestrator**
```powershell
cd backend
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```
*(Interactive OpenAPI docs available at `http://127.0.0.1:8000/docs`)*

**Terminal 3 — React Investigation Dashboard**
```powershell
npm --prefix frontend run dev
```
Open **`http://localhost:5173`** and sign in with the **Investigator** quick-fill button (`investigator` / `Investigate@123`).

## 2. Step-by-Step Demo Flow

1. **Dashboard Overview:** Highlight the KPIs, **Investigative Lead Notice**, indicator chart, and honest connector statuses (`Connected`, `Missing Credentials`, `Pending Approval`, `Simulated`).
2. **Cases & Scope:** Open case `CYB-2026-YT001` (fictional job-scam scenario). Show investigator-defined objective, turn limits, and forbidden actions (no OTP solicitation, no account expansion).
3. **Conversations & "Why this question?" (Explainable AI):**
   - Select the **Telegram** chat (`@brightjobs_hr_demo`): show English + Tanglish messages, QR-decoded payload (`upi://pay?pa=demo.hrpay@okaxis`), SHA-256 hash on every immutable message, and the **Chennai vs. Madurai contradiction**.
   - Inspect the right-hand **"Why this question?"** panel showing the triggering message ID, reasoning, safety checks, and proposed follow-up.
   - Select the **Instagram** chat (`@bright_careers_ig`): show **Tamil script** message extraction sharing the exact same fictional UPI ID.
   - Demonstrate **Pause**, **Resume**, **Take Over**, and manual reply controls.
4. **Adaptive E-Commerce Website Agent Lab:**
   - Open **Connectors & Web Agent**.
   - Click **Run on Site A (QuickDeals Mart)** — classic multi-page layout with floating live chat widget.
   - Click **Run on Site B (NovaBazaar Direct)** — completely different modern dark layout with inline merchant enquiry form.
   - Click **Test CAPTCHA Stop** — proves the agent halts immediately without attempting any bypass!
   - Inject a live **Tanglish / OTP test message** via the Test Harness simulator to watch LangGraph extract clues, flag escalation, and refuse OTP requests automatically.
5. **Cross-Platform Correlation Graph:**
   - Open **Correlation Graph** — interactive React Flow graph showing Telegram, Instagram, Site A, and cross-case Site B linked via fictional `demo.hrpay@okaxis`.
   - Emphasize: **amber solid animated edges** = exact shared identifier; **cyan dashed edges** = weaker similarity; always treated as **leads to verify, not proof of common identity**.
   - Approve or reject a lead with reviewer remarks.
6. **Evidence Preservation & Reports:**
   - Open **Evidence & Reports** → click **Verify Audit Hash Chain** (tamper-evident SHA-256 chain).
   - Export **PDF**, **XLSX**, **CSV**, and **JSON Evidence Bundle** and click **Verify** on any artifact to recompute SHA-256 integrity.
7. **AI Evaluation:**
   - Open **AI Evaluation** → inspect Precision, Recall, F1, Scam Accuracy, FP/FN rates, latency, and EN/TA/Tanglish breakdown.
