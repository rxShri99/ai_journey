from __future__ import annotations

import asyncio
import time
import zlib
from pathlib import Path

from ..config import get_settings
from ..demo_data import is_graveyard
from ..models import Asset, Project
from ..providers import fal, media_mock, video
from ..themes import DISPLAY_FONTS

MAX_ATTEMPTS = 3


def _dir(project: Project) -> Path:
    return get_settings().projects_dir / project.id / "assets"


def _palette(project: Project) -> dict:
    keys = ["bg", "surface", "stone", "ink", "muted", "accent", "accent2", "good", "bad"]
    return dict(zip(keys, [c.hex for c in project.direction.palette]))


def plan(project: Project) -> list[Asset]:
    assets = [
        Asset(key=r.key, kind=r.kind, role=r.role, aspect=r.aspect, prompt=r.prompt,
              seed=zlib.crc32(f"{project.direction.concept_name}:{r.key}".encode()) % 100000)
        for r in project.direction.asset_requirements
    ]
    if fal.live() and get_settings().fal_video_model:
        hero = project.direction.asset_requirements[0]
        assets.insert(-1, Asset(key="clip_hero", kind="video", role="Cinematic clip", aspect="16:9",
                                prompt=f"Slow push-in. {hero.prompt}"))
    return assets


async def _image(project: Project, asset: Asset, save) -> None:
    out = _dir(project) / f"{asset.key}.jpg"
    d = project.direction
    titled = asset.key in ("thumbnail", "social")
    if fal.live():
        asset.provider, asset.mode = "fal", "live"

        def status(msg: str):
            asset.params["queue"] = msg
            save()

        meta = await fal.generate_image(asset.prompt, asset.aspect, asset.seed, out, status)
        asset.model, asset.request_id = meta["model"], meta["request_id"]
        asset.params = {**meta["arguments"], "remote_url": meta["remote_url"]}
        if titled:
            from PIL import Image

            img = Image.open(out).convert("RGB")
            media_mock._title(img, d.concept_name, d.tagline, _palette(project), DISPLAY_FONTS[d.display_font]).save(out, quality=88)
            asset.params["title_overlay"] = "vybe (local)"
    else:
        asset.provider, asset.mode, asset.model = "VYBE mock generator", "mock", "procedural/pillow"
        scene = "graveyard" if is_graveyard(project.brief.idea) or "curated" in project.research.provider.lower() else "abstract"
        asset.params = await asyncio.to_thread(
            media_mock.generate, asset.key, asset.aspect, _palette(project), asset.seed, out, scene, d.concept_name, d.tagline,
            DISPLAY_FONTS[d.display_font],
        )
    asset.path = str(out)


async def _clip(project: Project, asset: Asset, save) -> None:
    hero = next((a for a in project.assets if a.key == "hero" and a.path), None)
    if not hero:
        raise RuntimeError("The hero image is needed before a clip can be generated")

    def status(msg: str):
        asset.params["queue"] = msg
        save()

    meta = await fal.generate_clip(asset.prompt, Path(hero.path), _dir(project) / "clip_hero.mp4", status)
    asset.provider, asset.mode, asset.model, asset.request_id = "fal", "live", meta["model"], meta["request_id"]
    asset.params = {**meta["arguments"], "remote_url": meta["remote_url"]}
    asset.path = str(_dir(project) / "clip_hero.mp4")


async def _video(project: Project, asset: Asset) -> None:
    if not video.available():
        raise RuntimeError("ffmpeg is not installed, so the promo video cannot be composed")
    out = _dir(project) / "promo.mp4"
    stills = {a.key: Path(a.path) for a in project.assets if a.kind == "image" and a.path}
    if not stills:
        raise RuntimeError("No stills are available to cut the promo from")
    meta = await video.compose(project.script.scenes, stills, _palette(project), _dir(project) / "_work", out,
                               DISPLAY_FONTS[project.direction.display_font])
    asset.provider, asset.model = "ffmpeg (local compositor)", "ken-burns + captions"
    asset.mode = "live" if fal.live() else "mock"
    asset.params = {**meta, "stills_from": "fal" if fal.live() else "VYBE mock generator"}
    asset.path = str(out)


async def generate(project: Project, asset: Asset, save, log) -> None:
    """One asset with retries. Never raises: failure is recorded on the asset."""
    asset.status, asset.error = "running", None
    save()
    for attempt in range(1, MAX_ATTEMPTS + 1):
        asset.attempts += 1
        try:
            if asset.key == "clip_hero":
                await _clip(project, asset, save)
            elif asset.kind == "video":
                await _video(project, asset)
            else:
                await _image(project, asset, save)
            asset.status, asset.updated_at = "done", time.time()
            asset.url = f"/files/{project.id}/assets/{Path(asset.path).name}?v={int(asset.updated_at)}"
            log(f"{asset.role} ({asset.key}) ready via {asset.provider}")
            break
        except Exception as e:
            asset.error = str(e)[:300]
            log(f"{asset.key} attempt {attempt} failed: {asset.error[:120]}")
            if attempt == MAX_ATTEMPTS:
                asset.status = "error"
            else:
                await asyncio.sleep(1.5 * attempt)
    save()


async def run(project: Project, log, save) -> list[Asset]:
    project.assets = plan(project)
    save()
    sem = asyncio.Semaphore(3)

    async def one(a: Asset):
        async with sem:
            await generate(project, a, save, log)

    await asyncio.gather(*(one(a) for a in project.assets if a.kind == "image"))
    for a in project.assets:
        if a.kind == "video":
            await generate(project, a, save, log)
    return project.assets
