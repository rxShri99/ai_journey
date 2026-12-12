"""Local promo compositor: Ken Burns over the generated stills, burned-in captions, optional narration."""
from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

from ..models import Scene
from .media_mock import font, rgb

W, H, FPS = 720, 1280, 25


def available() -> bool:
    return shutil.which("ffmpeg") is not None


async def _sh(*args: str) -> None:
    proc = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
    _, err = await proc.communicate()
    if proc.returncode:
        raise RuntimeError(f"{args[0]} failed: {err.decode()[-400:]}")


async def _duration(path: Path) -> float:
    proc = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path),
        stdout=asyncio.subprocess.PIPE,
    )
    out, _ = await proc.communicate()
    return float(out.decode().strip() or 0)


def _caption(text: str, pal: dict, out: Path, index: int, total: int, face: dict) -> None:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shade = Image.new("L", (1, H))
    for y in range(H):
        shade.putpixel((0, y), int(225 * max(0, (y / H - 0.42) / 0.58) ** 1.2))
    img.paste(Image.new("RGBA", (W, H), (*rgb(pal["bg"]), 255)), (0, 0), shade.resize((W, H)))
    d = ImageDraw.Draw(img)
    size = int(84 * face["scale"])
    f = font(face["file"], size)
    if face["file"] == "Syne.ttf":
        f.set_variation_by_axes([700])
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if d.textlength(trial, font=f) > W - 110 and cur:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    lines.append(cur)
    y = H - 210 - len(lines) * size
    d.text((56, y - 44), f"{index + 1:02d} / {total:02d}", font=font("IBMPlexMono-Regular.ttf", 22), fill=rgb(pal["accent"]))
    for line in lines:
        d.text((56, y), line, font=f, fill=rgb(pal["ink"]))
        y += size
    img.save(out)


async def narrate(text: str, out: Path) -> bool:
    """macOS `say` as the local narration stand-in. Returns False where it is unavailable."""
    if not shutil.which("say"):
        return False
    try:
        await _sh("say", "-v", "Daniel", "-r", "168", "-o", str(out), text)
    except RuntimeError:
        await _sh("say", "-r", "168", "-o", str(out), text)
    return out.exists()


async def compose(scenes: list[Scene], stills: dict[str, Path], pal: dict, workdir: Path, out: Path, face: dict | None = None) -> dict:
    face = face or {"file": "InstrumentSerif-Regular.ttf", "scale": 1}
    workdir.mkdir(parents=True, exist_ok=True)
    segments, cues, t, voiced = [], [], 0.0, False
    for i, scene in enumerate(scenes):
        still = stills.get(scene.asset_key) or next(iter(stills.values()))
        cap, audio, seg = workdir / f"cap{i}.png", workdir / f"vo{i}.aiff", workdir / f"seg{i}.mp4"
        _caption(scene.on_screen, pal, cap, i, len(scenes), face)
        has_voice = await narrate(scene.narration, audio)
        voiced = voiced or has_voice
        dur = max(3.6, (await _duration(audio)) + 0.7) if has_voice else 4.5
        frames = int(dur * FPS)
        zoom = "min(zoom+0.0007,1.2)" if i % 2 == 0 else "if(eq(on,1),1.18,max(zoom-0.0007,1.0))"
        audio_in = ["-i", str(audio)] if has_voice else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono"]
        await _sh(
            "ffmpeg", "-y", "-i", str(still), "-loop", "1", "-i", str(cap), *audio_in,
            "-filter_complex",
            f"[0:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
            f"zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}[bg];"
            f"[bg][1:v]overlay=0:0,fade=t=in:st=0:d=0.35,fade=t=out:st={dur - 0.35:.2f}:d=0.35,format=yuv420p[v];"
            f"[2:a]apad,aresample=44100[a]",
            "-map", "[v]", "-map", "[a]", "-frames:v", str(frames), "-t", f"{dur:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-ac", "1", str(seg),
        )
        segments.append(seg)
        cues.append((t, t + dur, scene.narration))
        t += dur
    listing = workdir / "concat.txt"
    listing.write_text("".join(f"file '{s}'\n" for s in segments))
    await _sh("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", "-movflags", "+faststart", str(out))

    def ts(x: float) -> str:
        return f"{int(x // 60):02d}:{x % 60:06.3f}"

    vtt = out.with_suffix(".vtt")
    vtt.write_text("WEBVTT\n\n" + "".join(f"{ts(a)} --> {ts(b)}\n{text}\n\n" for a, b, text in cues))
    return {"duration": round(t, 1), "scenes": len(scenes), "narration": "macOS say (local)" if voiced else "none",
            "width": W, "height": H, "captions": vtt.name}
