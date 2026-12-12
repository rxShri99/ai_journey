from __future__ import annotations

import asyncio
import logging
import shutil
import time
from pathlib import Path

from . import store
from .agents import creative_director, experience_designer, media_producer, researcher, reviewer, scriptwriter, visual_researcher
from .config import get_settings
from .models import Brief, Project, Publish, RemixRequest, Stage
from .providers import differ

log = logging.getLogger("vybe")

STAGES = [
    ("brief", "Brief Agent", "Chat briefing", "Collects your answers to the agents' questions into one brief."),
    ("visual", "Visual Researcher", "VASA · Pano MCP", "Finds design references and extracts their principles."),
    ("direction", "Creative Director", "fal any-llm · rules", "Decides the concept, palette, type and interaction."),
    ("research", "Researcher", "Firecrawl", "Gathers sourced facts and flags what is uncertain."),
    ("script", "Scriptwriter", "VYBE", "Writes narration, captions and every card in the game."),
    ("media", "Media Producer", "fal", "Generates stills and cuts the promo video."),
    ("experience", "Experience Designer", "fal · Differ bundle", "Designs and writes the piece itself, then its feed preview."),
    ("review", "Quality Reviewer", "VYBE · Differ check", "Runs the piece, checks its sources and its Differ bundle."),
    ("publish", "Publisher", "Differ", "Prepares the draft and waits for your approval."),
]
TIMEOUTS = {"media": 900, "research": 300, "experience": 1500, "review": 300, "direction": 180, "script": 240}

_live: dict[str, Project] = {}
_tasks: dict[str, asyncio.Task] = {}


def get(project_id: str) -> Project | None:
    return _live.get(project_id) or store.load(project_id)


def _fresh_stages() -> list[Stage]:
    return [Stage(key=k, agent=a, tool=t, description=d) for k, a, t, d in STAGES]


def create(brief: Brief) -> Project:
    project = Project(brief=brief, stages=_fresh_stages())
    _launch(project)
    return project


def _launch(project: Project) -> None:
    _live[project.id] = project
    store.save(project)
    _tasks[project.id] = asyncio.create_task(_run(project))


def busy(project_id: str) -> bool:
    task = _tasks.get(project_id)
    return bool(task and not task.done())


async def _stage(project: Project, stage: Stage, save, say) -> None:
    key = stage.key
    if key == "brief":
        b = project.brief
        b.idea = " ".join(b.idea.split())
        from .providers import llm

        picks = [a["answer"] for a in b.answers if a.get("answer")]
        parts = [" · ".join(picks)] if picks else []
        if not llm.available():
            parts.append(f"{b.question_count} questions, {b.difficulty}")
        parts += [x for x in (b.audience and f"for {b.audience}", b.tone) if x]
        stage.detail = "; ".join(parts) or "No preferences given: the agents decide"
        stage.mode = "live" if picks else None
    elif key == "visual":
        if project.moodboard is None:
            project.moodboard = await visual_researcher.run(project, say)
        m = project.moodboard
        stage.mode, stage.detail = m.mode, f"{len(m.references)} references · {m.provider}"
    elif key == "direction":
        if project.direction is None:
            project.direction = await creative_director.run(project, say)
        d = project.direction
        stage.mode, stage.detail = d.mode, f"“{d.concept_name}” · {d.theme} · {d.experience_format}"
    elif key == "research":
        if project.research is None:
            project.research = await researcher.run(project, say)
        r = project.research
        playable = sum(1 for f in r.facts if f.value and f.confidence != "uncertain")
        stage.mode = r.mode
        usable = sum(1 for f in r.facts if f.confidence != "uncertain")
        stage.detail = (r.provider if not r.facts else
                        f"{usable} usable facts, {len(r.facts) - usable} set aside, {len(r.sources)} sources, {len(r.conflicts)} caveats")
    elif key == "script":
        if project.script is None:
            project.script = await scriptwriter.run(project, say)
        s = project.script
        cards = f"{len(s.items)} cards · " if s.labels else ""
        stage.mode, stage.detail = s.mode, f"{len(s.scenes)} scenes · {cards}“{s.hook if not s.labels else s.question}”"
    elif key == "media":
        if not project.assets or any(a.status != "done" for a in project.assets):
            if not project.assets:
                await media_producer.run(project, say, save)
            else:
                for a in project.assets:
                    if a.status != "done":
                        await media_producer.generate(project, a, save, say)
        done = sum(a.status == "done" for a in project.assets)
        stage.mode = "live" if any(a.provider == "fal" for a in project.assets) else "mock"
        stage.detail = f"{done} of {len(project.assets)} assets ready"
        if done == 0:
            raise RuntimeError("No assets could be generated")
    elif key == "experience":
        project.experience = await experience_designer.run(project, say)
        stage.mode = "live"
        exp = project.experience
        stage.detail = f"{exp.spec.kind + ' · ' if exp.spec.bespoke else ''}{exp.files} files · {exp.bytes // 1024} KB · {'ready' if exp.spec.bespoke else 'playable'}"
    elif key == "review":
        project.review = await reviewer.run(project, say, save)
        r = project.review
        stage.mode = "live"
        notes = sum(i.severity != "fail" for i in r.issues)
        stage.detail = (f"{len(r.checks)} checks passed" + (f" · {notes} note(s)" if notes else "")
                        + (f" · {len(r.refinements)} fix(es) applied" if r.refinements else ""))
        if not r.passed:
            raise RuntimeError("; ".join(i.message for i in r.issues if i.severity == "fail")[:400])
    elif key == "publish":
        pub = project.publish
        pub.caption = project.script.share_caption
        pub.mode = "live" if differ.available() else "mock"
        pub.status = "ready"
        stage.mode = pub.mode
        stage.detail = "Ready. Nothing is uploaded until you approve."


async def _run(project: Project) -> None:
    settings = get_settings()

    def save():
        store.save(project)

    project.status = "running"
    try:
        for stage in project.stages:
            if stage.status in ("done", "awaiting_approval"):
                continue
            stage.status, stage.error, stage.started_at, stage.log = "running", None, time.time(), []
            save()

            def say(msg: str, stage=stage):
                stage.log.append(msg)
                save()

            try:
                await asyncio.gather(
                    asyncio.wait_for(_stage(project, stage, save, say), TIMEOUTS.get(stage.key, 120)),
                    asyncio.sleep(settings.vybe_stage_delay),
                )
            except Exception as e:
                log.exception("stage %s failed", stage.key)
                stage.status = "error"
                stage.error = "Timed out" if isinstance(e, asyncio.TimeoutError) else str(e)[:500]
                stage.finished_at = time.time()
                project.status = "error"
                save()
                return
            stage.status = "awaiting_approval" if stage.key == "publish" else "done"
            stage.finished_at = time.time()
            save()
        project.status = "done"
        save()
    finally:
        _live.pop(project.id, None)
        _tasks.pop(project.id, None)


def retry(project: Project) -> Project:
    for stage in project.stages:
        if stage.status == "error":
            stage.status, stage.error = "pending", None
    _launch(project)
    return project


def remix(parent: Project, req: RemixRequest) -> Project:
    settings = get_settings()
    brief = parent.brief.model_copy(deep=True)
    restyle = bool(req.theme and parent.direction and req.theme != parent.direction.theme)
    if req.difficulty:
        brief.difficulty = req.difficulty
    if req.question_count:
        brief.question_count = req.question_count
    if req.theme:
        brief.style, brief.aesthetic = req.theme, ""
    if req.format:
        brief.format = req.format
    child = Project(brief=brief, stages=_fresh_stages(), remix_of=parent.id, research=parent.research,
                    script=parent.script.model_copy(deep=True) if parent.script else None)
    if not restyle:
        child.moodboard, child.direction = parent.moodboard, parent.direction
        src, dst = settings.projects_dir / parent.id / "assets", settings.projects_dir / child.id / "assets"
        if src.exists():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("_work"))
            child.assets = [
                a.model_copy(update={
                    "path": str(dst / Path(a.path).name) if a.path else None,
                    "url": a.url.replace(f"/files/{parent.id}/", f"/files/{child.id}/") if a.url else None,
                })
                for a in parent.assets
            ]
    if child.script:
        from .agents.scriptwriter import rank_cuts

        for rank, cut in zip(child.script.ranks, rank_cuts(brief.question_count)):
            rank["min"] = cut
    if req.format and child.direction:
        from .agents.creative_director import FORMAT_NAMES

        child.direction = child.direction.model_copy(update={"format_key": req.format, "experience_format": FORMAT_NAMES[req.format]})
    _launch(child)
    return child


def refine(parent: Project, instruction: str) -> Project:
    """A new project that keeps everything and asks the Experience Designer for one change."""
    settings = get_settings()
    child = parent.model_copy(deep=True, update={"remix_of": parent.id, "change_request": instruction, "notices": []})
    child.id, child.created_at = Project(brief=parent.brief).id, time.time()
    src, dst = settings.projects_dir / parent.id, settings.projects_dir / child.id
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("_work", "*.zip", ".differ", "differ-bit.json"))
    swap = lambda v: v.replace(f"/{parent.id}/", f"/{child.id}/") if isinstance(v, str) else v  # noqa: E731
    for a in child.assets:
        a.path, a.url = swap(a.path), swap(a.url)
    if child.experience:
        e = child.experience
        e.bundle_dir, e.index_url, e.preview_url, e.zip_url = swap(e.bundle_dir), swap(e.index_url), swap(e.preview_url), swap(e.zip_url)
    child.review, child.publish = None, Publish()
    for stage in child.stages:
        if stage.key in ("experience", "review", "publish"):
            stage.status, stage.detail, stage.log, stage.error = "pending", "", [], None
    _launch(child)
    return child


async def regenerate(project: Project, key: str) -> None:
    def save():
        store.save(project)

    _live[project.id] = project
    try:
        asset = next(a for a in project.assets if a.key == key)
        asset.seed += 1
        await media_producer.generate(project, asset, save, lambda m: None)
        if project.experience and project.experience.spec.bespoke:
            experience_designer.refresh_images(project)
        elif key in ("background", "hero") and project.experience:
            project.experience = experience_designer.render(project)
        if project.experience:
            project.publish = Publish(status="ready", mode=project.publish.mode, handle=project.publish.handle,
                                      caption=project.publish.caption)
        save()
    finally:
        _live.pop(project.id, None)
        _tasks.pop(project.id, None)


async def publish(project: Project, caption: str, post: bool = False, session: str | None = None) -> Project:
    pub = project.publish
    pub.caption, pub.status, pub.error = caption, "publishing", None
    store.save(project)
    stage = next(s for s in project.stages if s.key == "publish")
    if not differ.available():
        pub.status, pub.mode = "draft", "mock"
        pub.receipt = {"simulated": True, "note": "Differ helper not installed; nothing was uploaded."}
        stage.status, stage.detail = "done", "Simulated draft (Differ helper not installed)"
    else:
        account = await differ.connection(session)
        pub.handle = account.get("handle")
        pub.guest = account.get("state") != "connected"
        receipt = await differ.publish(Path(project.experience.bundle_dir), caption, post, session)
        pub.expires_at = receipt.get("expiresAt") if pub.guest else None
        code = receipt.pop("_exit", 0)
        pub.receipt = receipt
        url = (receipt.get("claimUrl") if pub.guest else None) or receipt.get("url") or receipt.get("claimUrl")
        if code or not url:
            pub.status = "error"
            pub.error = str(receipt.get("message") or receipt.get("error") or receipt)[:400]
            stage.detail = "Differ refused the upload"
        elif post and not receipt.get("draft"):
            pub.status, pub.url, pub.handle = "posted", url, receipt.get("accountHandle") or pub.handle
            stage.status = "done"
            stage.detail = "Posted on Differ. Anyone with the link can open it."
            if pub.guest:
                pub.url = receipt.get("claimUrl") or url
        else:
            pub.status, pub.url = "draft", url
            stage.status = "done"
            stage.detail = "Saved to Differ as a draft. Preview it there, confirm the caption and publish."
    store.save(project)
    return project
