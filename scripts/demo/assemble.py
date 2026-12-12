"""Cuts the recorded scenes into the demo video: speed-ups, voiceover, captions, title and end cards.

    cd backend && uv run python ../scripts/demo/assemble.py

Reads data/demo/<scene>/ (from capture.mjs), writes data/demo/vybe-demo.mp4. Needs ffmpeg and macOS `say`.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "demo"
FONTS = ROOT / "backend" / "vybe" / "templates" / "experience" / "fonts"
W, H, FPS = 1920, 1080, 30
VOICE, RATE = "Daniel", "172"
SPOKEN = {"VYBE": "Vibe", "VASA": "Vahsa", "fal": "fal", "Differ": "Differ"}

# (scene, [(from marker, to marker, seconds it should last)], [(marker the line starts at, text)])
SCENES = [
    ("landing", [], [
        ("start", "This is VYBE, an AI creative studio. You describe an idea, and a team of agents turns it into something people can open, touch and pass on."),
        ("demos", "Everything on this page was made by that pipeline. This one tells the Apollo 11 landing through an invented flight controller. You pull the lever, and the story moves on."),
        ("hydra", "This one is a lullaby for toddlers. No score, no timer. Not every idea is a quiz."),
        ("how", "Nine agents share the work, each with one job and one tool."),
    ]),
    ("builder", [("gen", "ready", 20)], [
        ("start", "Let's make one. The builder is a chat, and each visitor can connect their own Differ account."),
        ("typing", "I give it a single line."),
        ("q0", "Before anything is made, four agents each ask one question. The creative director asks about the look. The experience designer asks what kind of piece it should be. Then the researcher and the scriptwriter."),
        ("gen", "Then the team gets to work. VASA finds design references. Firecrawl gathers facts with their sources. fal generates the images, and writes the piece itself. This takes a few minutes, so it is sped up here."),
        ("ready", "When it is ready, the screen splits: the conversation on the left, the live piece on the right. It was run in a real browser and checked before it reached me."),
    ]),
    ("rework", [("gen", "ready", 9)], [
        ("start", "I can ask for changes in plain words. A new version takes its place, and the earlier one is kept."),
    ]),
    ("studio", [], [
        ("start", "The studio shows what every agent produced: the researcher's findings and where they came from, and the checks the reviewer ran."),
        ("direction", "The creative direction, with its palette, typeface and the references behind it."),
        ("assets", "And every generated image, each of which can be regenerated on its own."),
    ]),
    ("post", [], [
        ("start", "When I am happy with it, I post it to Differ, as a private draft or publicly, on my own account or as a guest."),
    ]),
]
TITLE_LINE = "VYBE. Ideas deserve to be experienced."
END_LINE = "VYBE. From an idea, to something people can experience."


def sh(*args: str) -> str:
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"{args[0]} failed:\n{r.stderr[-1500:]}")
    return r.stdout


def duration(path: Path) -> float:
    return float(sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)).strip())


def font(name: str, size: int, weight: int | None = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / name), size)
    if weight:
        f.set_variation_by_axes([weight])
    return f


def speak(text: str, out: Path) -> float:
    for word, sound in SPOKEN.items():
        text = re.sub(rf"\b{word}\b", sound, text)
    sh("say", "-v", VOICE, "-r", RATE, "-o", str(out), text)
    return duration(out)


def caption(text: str, out: Path) -> None:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = font("SpaceGrotesk.ttf", 40, 500)
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if d.textlength(trial, font=f) > 1380 and cur:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    lines.append(cur)
    lh, pad = 54, 26
    width = max(d.textlength(ln, font=f) for ln in lines)
    top = H - 70 - lh * len(lines) - pad * 2
    d.rounded_rectangle([(W - width) / 2 - 36, top, (W + width) / 2 + 36, top + lh * len(lines) + pad * 2], radius=22, fill=(10, 10, 10, 225))
    for i, ln in enumerate(lines):
        d.text((W / 2, top + pad + lh * i + lh / 2), ln, font=f, fill=(247, 245, 241, 255), anchor="mm")
    img.save(out)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.?!])\s+", text) if s.strip()]


def card(out: Path, label: str, title: str, line: str, foot: str = "") -> None:
    img = Image.new("RGB", (W, H), (10, 10, 10))
    d = ImageDraw.Draw(img)
    x = 190
    d.ellipse([x, 318, x + 14, 332], fill=(196, 120, 74))
    d.text((x + 34, 325), label.upper(), font=font("IBMPlexMono-Regular.ttf", 26), fill=(166, 161, 153), anchor="lm")
    d.text((x - 8, 380), title, font=font("InstrumentSerif-Regular.ttf", 250), fill=(247, 245, 241))
    tw = d.textlength(title, font=font("InstrumentSerif-Regular.ttf", 250))
    d.text((x - 8 + tw, 380), ".", font=font("InstrumentSerif-Regular.ttf", 250), fill=(196, 120, 74))
    d.text((x, 690), line, font=font("InstrumentSerif-Italic.ttf", 76), fill=(232, 199, 171))
    if foot:
        d.text((x, 830), foot, font=font("IBMPlexMono-Regular.ttf", 28), fill=(125, 120, 111))
    img.save(out)


ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS),
       "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2"]


def card_clip(name: str, png: Path, line: str) -> Path:
    work = OUT / "_work"
    voice = work / f"{name}.aiff"
    length = max(3.6, speak(line, voice) + 1.3)
    out = work / f"{name}.mp4"
    sh("ffmpeg", "-y", "-loop", "1", "-i", str(png), "-i", str(voice), "-filter_complex",
       f"[0:v]fade=t=in:st=0:d=0.5,fade=t=out:st={length - 0.5:.2f}:d=0.5[v];[1:a]adelay=500:all=1,apad[a]",
       "-map", "[v]", "-map", "[a]", "-t", f"{length:.2f}", *ENC, str(out))
    return out


def scene_clip(name: str, speedups: list, lines: list) -> Path | None:
    src = OUT / name
    if not (src / "meta.json").exists():
        print(f"  {name}: not recorded, skipped")
        return None
    meta = json.loads((src / "meta.json").read_text())
    frames, marks = meta["frames"], meta["markers"]
    work = OUT / "_work"

    windows = []
    for a, b, target in speedups:
        if a in marks and b in marks and marks[b] - marks[a] > target:
            windows.append((marks[a], marks[b], (marks[b] - marks[a]) / target))

    def speed(t: float) -> float:
        return next((s for a, b, s in windows if a <= t < b), 1.0)

    # Each frame is shown until the next one arrives, faster inside a speed-up window.
    listing, clock, out_time = [], 0.0, {}
    pending = sorted(marks.items(), key=lambda kv: kv[1])
    for i, fr in enumerate(frames):
        nxt = frames[i + 1]["t"] if i + 1 < len(frames) else meta["end"]
        while pending and pending[0][1] <= fr["t"]:
            out_time[pending.pop(0)[0]] = clock
        shown = max(0.0, nxt - fr["t"]) / speed(fr["t"])
        if shown < 1 / 120 and i + 1 < len(frames):
            continue
        listing.append(f"file '{src / fr['file']}'\nduration {shown:.4f}\n")
        clock += shown
    for key, _ in pending:
        out_time[key] = clock
    listing.append(f"file '{src / frames[-1]['file']}'\n")
    concat = work / f"{name}.txt"
    concat.write_text("".join(listing))
    raw = work / f"{name}_raw.mp4"
    sh("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-vf", f"fps={FPS},scale={W}:{H}:flags=lanczos,format=yuv420p",
       "-c:v", "libx264", "-preset", "medium", "-crf", "17", str(raw))
    video_len = duration(raw)

    cues, cursor = [], 0.0
    for marker, text in lines:
        start = max(out_time.get(marker, cursor) + 0.45, cursor + 0.45)
        for k, sentence in enumerate(sentences(text)):
            idx = len(cues)
            voice, png = work / f"{name}_{idx}.aiff", work / f"{name}_{idx}.png"
            length = speak(sentence, voice)
            caption(sentence, png)
            begin = start if k == 0 else cursor + 0.28
            cues.append((begin, begin + length, voice, png))
            cursor = begin + length
    total = max(video_len, cursor + 0.9)

    inputs = ["-i", str(raw)]
    for _, _, voice, png in cues:
        inputs += ["-i", str(png)]
    for _, _, voice, png in cues:
        inputs += ["-i", str(voice)]
    n = len(cues)
    graph = [f"[0:v]tpad=stop_mode=clone:stop_duration={max(0.0, total - video_len) + 0.2:.2f}[v0]"]
    for i, (a, b, _, _) in enumerate(cues):
        graph.append(f"[v{i}][{1 + i}:v]overlay=0:0:enable='between(t,{a:.2f},{b + 0.15:.2f})'[v{i + 1}]")
    for i, (a, _, _, _) in enumerate(cues):
        graph.append(f"[{1 + n + i}:a]adelay={int(a * 1000)}:all=1[a{i}]")
    graph.append("".join(f"[a{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0:duration=longest,apad[a]")
    out = work / f"{name}.mp4"
    sh("ffmpeg", "-y", *inputs, "-filter_complex", ";".join(graph), "-map", f"[v{n}]", "-map", "[a]", "-t", f"{total:.2f}", *ENC, str(out))
    sped = ", ".join(f"{b - a:.0f}s shown in {(b - a) / s:.0f}s" for a, b, s in windows)
    print(f"  {name}: {total:.1f}s" + (f" ({sped})" if sped else ""))
    return out


def main() -> None:
    work = OUT / "_work"
    work.mkdir(parents=True, exist_ok=True)
    card(work / "title.png", "AI creative studio", "VYBE", "Ideas deserve to be experienced.")
    card(work / "end.png", "Built with VASA · fal · Firecrawl · Differ", "VYBE", "Ideas deserve to be experienced.", "vybe-studio-342.netlify.app")
    clips = [card_clip("title", work / "title.png", TITLE_LINE)]
    clips += [c for c in (scene_clip(*s) for s in SCENES) if c]
    clips.append(card_clip("end", work / "end.png", END_LINE))
    listing = work / "final.txt"
    listing.write_text("".join(f"file '{c}'\n" for c in clips))
    final = OUT / "vybe-demo.mp4"
    sh("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", "-movflags", "+faststart", str(final))
    print(f"{final} · {duration(final):.0f}s · {final.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
