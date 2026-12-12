"""fal queue API through the official fal-client SDK (https://fal.ai/docs)."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import httpx

from ..config import get_settings

IMAGE_SIZES = {"16:9": "landscape_16_9", "2:3": "portrait_4_3", "1:1": "square_hd", "9:16": "portrait_16_9"}


def live() -> bool:
    s = get_settings()
    return bool(s.fal_key) and not s.vybe_demo_mode


async def _run(model: str, arguments: dict, on_status: Callable[[str], None]) -> tuple[dict, str]:
    import fal_client

    client = fal_client.AsyncClient(key=get_settings().fal_key)
    handle = await client.submit(model, arguments)
    on_status(f"queued {handle.request_id}")
    async for event in handle.iter_events(interval=1.0):
        if isinstance(event, fal_client.Queued):
            on_status(f"in queue (position {event.position})")
        elif isinstance(event, fal_client.InProgress):
            on_status("generating")
    return await handle.get(), handle.request_id


async def _download(url: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
        r = await client.get(url)
        r.raise_for_status()
        out.write_bytes(r.content)


async def generate_image(prompt: str, aspect: str, seed: int, out: Path, on_status: Callable[[str], None]) -> dict:
    model = get_settings().fal_image_model
    args = {"prompt": prompt, "image_size": IMAGE_SIZES.get(aspect, "landscape_16_9"), "num_images": 1, "seed": seed}
    result, request_id = await _run(model, args, on_status)
    url = result["images"][0]["url"]
    await _download(url, out)
    return {"model": model, "arguments": args, "request_id": request_id, "remote_url": url}


async def generate_clip(prompt: str, image: Path, out: Path, on_status: Callable[[str], None]) -> dict:
    """Image-to-video with the model named in FAL_VIDEO_MODEL (it must accept prompt + image_url)."""
    import fal_client

    s = get_settings()
    client = fal_client.AsyncClient(key=s.fal_key)
    image_url = await client.upload_file(str(image))
    args = {"prompt": prompt, "image_url": image_url}
    result, request_id = await _run(s.fal_video_model, args, on_status)
    url = (result.get("video") or {}).get("url")
    if not url:
        raise RuntimeError(f"{s.fal_video_model} returned no video url")
    await _download(url, out)
    return {"model": s.fal_video_model, "arguments": args, "request_id": request_id, "remote_url": url}
