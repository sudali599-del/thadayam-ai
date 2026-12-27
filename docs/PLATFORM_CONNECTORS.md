# Thadayam AI — Platform Connectors, Permissions & Known Limitations

> This document fulfills **Submission Requirements #3, #4, and #9** of the official problem statement.
> Unavailable integrations are explicitly marked `Missing Credentials` or `Pending Approval` — **never** labeled operational.

## Standardized Connector Architecture

All platform adapters implement `BaseConnector` (`backend/app/connectors/base.py`):
- `check_status()` — honest health & credential check
- `receive_messages()` — polling ingestion (where supported)
- `send_message()` — permitted outgoing reply delivery
- `get_history()` — authorized history retrieval
- `get_delivery_status()` — message delivery tracking
- `handle_attachment()` — authorized media/QR reference handling
- `capabilities()` & `outstanding_requirements()`

AI conversation, extraction, correlation, and reporting agents remain **100% independent** of platform-specific APIs.

## Integration Matrix

| Platform | Official Mechanism | Status Without Tokens | Outbound Init | History Pull | Webhook Route |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **E-Commerce Websites** | Adaptive Playwright Chromium + Semantic HTML DOM Fallback | `Connected` (Authorized Test Sites A & B) | Yes | Yes | N/A |
| **Local Test Harness** | Internal authorized simulator (`is_simulated=true`) | `Simulated` (**NOT live**) | Yes | Yes | N/A |
| **Telegram** | Official Bot API (`api.telegram.org`) | `Missing Credentials` | No (user initiates) | No (updates only) | `/api/connectors/webhooks/telegram` |
| **WhatsApp** | Meta WhatsApp Business Cloud API | `Missing Credentials` | No (24h window / template) | No | `/api/connectors/webhooks/whatsapp` |
| **Instagram DM** | Meta Instagram Graph API | `Pending Approval` | No (24h window) | Yes | `/api/connectors/webhooks/instagram` |
| **Facebook Messenger** | Meta Messenger Graph API | `Missing Credentials` | No (24h window) | Yes | `/api/connectors/webhooks/messenger` |
| **X (Twitter)** | Official X API v2 DM REST | `Missing Credentials` | No (restricted) | Yes | `/api/connectors/webhooks/x` |

## Outstanding Access Requirements & Known Limitations

1. **Meta Platforms (WhatsApp, Messenger, Instagram):** Require Meta Developer App Review for `instagram_manage_messages`, `pages_messaging`, and `whatsapp_business_messaging`, plus HTTPS public webhook endpoints and permanent System User tokens.
2. **Personal Instagram / WhatsApp Accounts:** Not supported by official APIs. Only Business/Professional accounts linked to Meta Pages are permitted.
3. **Telegram Bot API:** Cannot initiate unsolicited messages to arbitrary users; consenting test participants must message the bot first.
4. **X (Twitter) API v2:** DM endpoints require paid Basic/Pro developer tier access and OAuth 2.0 user context tokens.
5. **CAPTCHA / Auth Walls on Websites:** By design and official policy, the adaptive E-Commerce Agent halts immediately upon encountering CAPTCHAs, bot challenges, login walls, or domains outside `ALLOWED_ECOMMERCE_DOMAINS`.
6. **PDF Non-Latin Script Rendering:** ReportLab's built-in Helvetica renders ASCII/Latin text cleanly; Tamil Unicode strings are preserved verbatim in UTF-8 inside the **CSV, XLSX, and JSON Evidence Bundles**.
