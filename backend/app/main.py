from __future__ import annotations

from contextlib import asynccontextmanager
import asyncio

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import alerts_eval_system, auth, cases, connectors, conversations, evidence_reports, intelligence
from app.core.config import SCREENSHOTS_DIR, get_settings
from app.core.database import SessionLocal, init_db
from app.services.events import ws_manager
from app.services.live_poller import telegram_live_poller
from app.services.seeder import seed_database

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    stop_event = asyncio.Event()
    poller_task = asyncio.create_task(telegram_live_poller(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        poller_task.cancel()
        try:
            await poller_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="Thadayam AI — Agentic Honeypot Investigation API",
    description=(
        "Team Yaazhi Techies backend API powering authorized multi-platform cybercrime honeypot "
        "engagement, LangGraph multi-agent orchestration, Tamil/English/Tanglish analysis, "
        "evidence preservation (SHA-256), and PDF/CSV/XLSX reporting."
    ),
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount captured Playwright screenshots
app.mount("/screenshots", StaticFiles(directory=str(SCREENSHOTS_DIR)), name="screenshots")

# Register API routers
app.include_router(auth.router)
app.include_router(cases.router)
app.include_router(connectors.router)
app.include_router(conversations.router)
app.include_router(intelligence.router)
app.include_router(evidence_reports.router)
app.include_router(alerts_eval_system.router)


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name, "version": settings.app_version}


@app.websocket("/ws/alerts")
async def ws_alerts(websocket: WebSocket):
    await ws_manager.connect_alerts(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_alerts(websocket)


@app.websocket("/ws/cases/{case_id}")
async def ws_case(websocket: WebSocket, case_id: str):
    await ws_manager.connect_case(case_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_case(case_id, websocket)
