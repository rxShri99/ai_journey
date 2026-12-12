from __future__ import annotations

import asyncio
import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import orchestrator, store
from .agents import briefing, voice
from .config import ROOT, get_settings
from .demo_data import EXAMPLE_PROMPTS
from .models import Brief, Briefing, BriefingRequest, IntentRequest, Project, RefineRequest, PublishRequest, RemixRequest, VoiceReply, VoiceTurn
from .providers import differ
from .themes import THEMES

logging.basicConfig(level=logging.INFO)
settings = get_settings()
app = FastAPI(title="VYBE", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


def _project(project_id: str) -> Project:
    project = orchestrator.get(project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return project


@app.get("/api/config")
def config() -> dict:
    return {
        "demo_mode": settings.vybe_demo_mode,
        "integrations": settings.integrations(),
        "themes": [{"key": k, "label": t["label"], "palette": t["palette"]} for k, t in THEMES.items()],
        "examples": EXAMPLE_PROMPTS,
    }


@app.get("/api/projects")
def projects() -> list[dict]:
    return store.list_projects()


@app.post("/api/projects")
async def create(brief: Brief) -> Project:
    return orchestrator.create(brief)


@app.get("/api/projects/{project_id}")
def read(project_id: str) -> Project:
    return _project(project_id)


@app.post("/api/projects/{project_id}/retry")
async def retry(project_id: str) -> Project:
    project = _project(project_id)
    if orchestrator.busy(project_id):
        raise HTTPException(409, "This project is still running")
    return orchestrator.retry(project)


@app.post("/api/projects/{project_id}/assets/{key}/regenerate")
async def regenerate(project_id: str, key: str) -> Project:
    project = _project(project_id)
    if orchestrator.busy(project_id):
        raise HTTPException(409, "This project is still running")
    asset = next((a for a in project.assets if a.key == key), None)
    if not asset:
        raise HTTPException(404, "Asset not found")
    asset.status = "running"
    store.save(project)
    orchestrator._tasks[project_id] = asyncio.create_task(orchestrator.regenerate(project, key))
    return project


@app.post("/api/projects/{project_id}/remix")
async def remix(project_id: str, req: RemixRequest) -> Project:
    project = _project(project_id)
    if not project.script:
        raise HTTPException(409, "Finish generating this project before remixing it")
    if req.theme and req.theme not in THEMES:
        raise HTTPException(422, "Unknown theme")
    return orchestrator.remix(project, req)


@app.post("/api/projects/{project_id}/refine")
async def refine(project_id: str, req: RefineRequest) -> Project:
    project = _project(project_id)
    if not project.experience or not project.experience.spec.bespoke:
        raise HTTPException(409, "Only a finished bespoke piece can be revised this way")
    return orchestrator.refine(project, req.instruction)


@app.post("/api/projects/{project_id}/intent")
async def intent(project_id: str, req: IntentRequest) -> dict:
    """Is a follow-up message a change to this piece, or a new idea?"""
    project = _project(project_id)
    if not project.experience:
        return {"intent": "new"}
    if not project.experience.spec.bespoke:
        return {"intent": "template"}
    return {"intent": await briefing.classify(req.message, project.experience.spec.title)}


def _session(request: Request) -> str | None:
    sid = request.headers.get("x-vybe-session", "")
    return sid if differ.SESSION.fullmatch(sid) else None


@app.get("/api/differ")
async def differ_status(request: Request) -> dict:
    """The Differ account this browser is connected to. Also completes a pairing that is waiting for approval."""
    if not differ.available():
        return {"available": False, "state": "unavailable", "handle": None}
    status = await differ.connection(_session(request))
    return {"available": True, "state": status.get("state", "unknown"), "handle": status.get("handle"),
            "retry_after": status.get("retryAfter"), "message": status.get("message")}


@app.post("/api/differ/connect")
async def differ_connect(request: Request) -> dict:
    session = _session(request)
    if not session:
        raise HTTPException(400, "This browser has no VYBE session yet. Reload the page and try again.")
    if not differ.available():
        raise HTTPException(409, "The Differ helper is not installed on this machine")
    status = await differ.connection(session)
    if status.get("state") == "connected":
        return {"state": "connected", "handle": status.get("handle")}
    started = await differ.connect(session)
    if started.get("_exit") or not started.get("url"):
        raise HTTPException(502, str(started.get("message") or started.get("error") or "Differ did not start pairing")[:300])
    return {"state": started.get("state", "awaiting_approval"), "url": started["url"], "code": started.get("code"),
            "expires_in": started.get("expiresIn", 600), "retry_after": 5}


@app.post("/api/differ/disconnect")
async def differ_disconnect(request: Request) -> dict:
    session = _session(request)
    if session and differ.available():
        await differ.disconnect(session)
    return {"available": differ.available(), "state": "guest", "handle": None}


@app.post("/api/projects/{project_id}/publish")
async def publish(project_id: str, req: PublishRequest, request: Request) -> Project:
    project = _project(project_id)
    if not req.approved:
        raise HTTPException(400, "Publishing needs explicit approval")
    if not project.experience or not project.review or not project.review.passed:
        raise HTTPException(409, "The experience has not passed review yet")
    if orchestrator.busy(project_id) or project.publish.status == "publishing":
        raise HTTPException(409, "This project is busy")
    return await orchestrator.publish(project, req.caption, req.post, _session(request))


@app.post("/api/briefing")
async def brief_questions(req: BriefingRequest) -> Briefing:
    return await briefing.run(req.idea)


@app.post("/api/voice")
async def voice_turn(turn: VoiceTurn) -> VoiceReply:
    return await voice.turn(turn.session_id, turn.message)


app.mount("/files", StaticFiles(directory=settings.projects_dir), name="files")
dist = ROOT / "frontend" / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="app")
