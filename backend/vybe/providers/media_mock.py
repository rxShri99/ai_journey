"""Local procedural image generation: the mock stand-in for fal, deterministic per seed."""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from ..config import FONTS

SIZES = {"16:9": (1600, 900), "2:3": (1080, 1620), "1:1": (1080, 1080), "9:16": (1080, 1920)}


def rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def mix(a, b, t: float):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def lum(c) -> float:
    return (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def _gradient(w: int, h: int, stops: list[tuple[float, tuple]]) -> Image.Image:
    col = Image.new("RGB", (1, h))
    px = col.load()
    for y in range(h):
        t = y / (h - 1)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                px[0, y] = mix(c0, c1, (t - t0) / (t1 - t0 or 1))
                break
    return col.resize((w, h))


def _glow(img: Image.Image, cx: float, cy: float, r: float, color, strength: float) -> None:
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=int(255 * strength))
    mask = mask.filter(ImageFilter.GaussianBlur(r * 0.55))
    img.paste(Image.new("RGB", (w, h), color), (0, 0), mask)


def _stone(d: ImageDraw.ImageDraw, x: float, base: float, sw: float, sh: float, fill, rim, kind: int, light_left: bool):
    if kind == 0:
        d.rounded_rectangle([x, base - sh, x + sw, base + 4], radius=sw / 2, fill=fill)
        d.rectangle([x, base - sh / 2, x + sw, base + 4], fill=fill)
    elif kind == 1:
        d.rounded_rectangle([x, base - sh * 0.85, x + sw, base + 4], radius=sw * 0.12, fill=fill)
    elif kind == 2:
        bar = sw * 0.26
        d.rectangle([x + sw / 2 - bar / 2, base - sh * 1.1, x + sw / 2 + bar / 2, base + 4], fill=fill)
        d.rectangle([x, base - sh * 0.82, x + sw, base - sh * 0.82 + bar], fill=fill)
    else:
        d.polygon([(x + sw * 0.25, base + 4), (x + sw * 0.35, base - sh * 1.2), (x + sw / 2, base - sh * 1.38),
                   (x + sw * 0.65, base - sh * 1.2), (x + sw * 0.75, base + 4)], fill=fill)
    if kind < 2:
        ex = x + 1 if light_left else x + sw - 2
        top = base - sh * (0.55 if kind == 0 else 0.8)
        d.line([ex, top, ex, base], fill=rim, width=max(1, int(sw * 0.035)))


def _finish(img: Image.Image, seed: int, grain: float = 0.07, vignette: float = 0.55) -> Image.Image:
    w, h = img.size
    noise = Image.effect_noise((w // 2, h // 2), 42).resize((w, h)).convert("RGB")
    img = Image.blend(img, ImageChops.overlay(img, noise), grain * 6)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).ellipse([-w * 0.25, -h * 0.25, w * 1.25, h * 1.25], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(min(w, h) * 0.22))
    dark = Image.new("RGB", (w, h), (0, 0, 0))
    return Image.composite(img, Image.blend(img, dark, vignette), mask)


def paint_graveyard(key: str, w: int, h: int, pal: dict, seed: int) -> Image.Image:
    rnd = random.Random(f"{key}:{seed}")
    bg, ink, accent, accent2 = (rgb(pal[k]) for k in ("bg", "ink", "accent", "accent2"))
    dark = lum(bg) < 0.4
    deep = bg if dark else ink
    haze = accent2 if dark else rgb(pal["stone"])
    horizon = h * (0.58 if key != "background" else 0.66)
    sky = (
        [(0, mix(deep, haze, 0.18)), (horizon / h * 0.75, mix(deep, haze, 0.62)), (horizon / h, mix(haze, accent, 0.45)), (1, deep)]
        if dark
        else [(0, bg), (horizon / h, mix(bg, haze, 0.7)), (1, mix(bg, ink, 0.35))]
    )
    img = _gradient(w, h, sky)
    mx = w * rnd.uniform(0.2, 0.8) if key != "ill_stone" else w * 0.5
    my = h * rnd.uniform(0.16, 0.3)
    mr = min(w, h) * rnd.uniform(0.07, 0.1)
    _glow(img, mx, my, mr * 5.5, mix(haze, accent, 0.6), 0.5)
    _glow(img, mx, my, mr * 2.2, mix(accent, ink, 0.5), 0.6)
    d = ImageDraw.Draw(img)
    d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=mix(ink, accent, 0.12) if dark else mix(bg, accent, 0.5))

    if key == "ill_city":
        x = -20
        while x < w:
            bw, bh = rnd.uniform(0.05, 0.11) * w, rnd.uniform(0.18, 0.46) * h
            col = mix(haze, deep, rnd.uniform(0.25, 0.5))
            d.rectangle([x, horizon - bh, x + bw, horizon + 10], fill=col)
            for wy in range(int(horizon - bh + 14), int(horizon - 10), 22):
                for wx in range(int(x + 9), int(x + bw - 12), 18):
                    if rnd.random() < 0.05:
                        d.rectangle([wx, wy, wx + 7, wy + 10], fill=mix(accent, ink, 0.5))
            x += bw + rnd.uniform(2, 14)

    layers = 4 if key != "background" else 3
    for li in range(layers):
        t = li / (layers - 1)
        base = horizon + (h - horizon) * (t**1.5) * 0.78
        col = mix(mix(haze, deep, 0.55), deep, t)
        rim = mix(col, mix(accent, ink, 0.4), 0.55 - 0.25 * t)
        ph, amp = rnd.uniform(0, 6), h * 0.012 * (1 + t)
        pts = [(x, base + math.sin(x / w * 5 + ph) * amp + math.sin(x / w * 13 + ph * 2) * amp * 0.4) for x in range(0, w + 40, 40)]
        d.polygon([(0, h), *pts, (w, h)], fill=col)
        scale = (0.035 + 0.075 * t) * min(w, h * 1.4)
        n = int(rnd.uniform(5, 8) * (1.5 - t * 0.7) * (w / h + 0.6)) if key != "ill_stone" or li < layers - 1 else 0
        if key == "background":
            n = int(n * 0.6)
        for _ in range(n):
            sw = scale * rnd.uniform(0.75, 1.25)
            sx = rnd.uniform(-sw, w)
            _stone(d, sx, base + math.sin(sx / w * 5 + ph) * amp + 2, sw, sw * rnd.uniform(1.15, 1.7), col, rim,
                   rnd.choice([0, 0, 0, 1, 1, 2, 3]), sx > mx)
        if li < layers - 1:
            fog = Image.new("L", (w, h), 0)
            fd = ImageDraw.Draw(fog)
            for _ in range(5):
                fx, fw = rnd.uniform(-0.2, 1) * w, rnd.uniform(0.3, 0.7) * w
                fd.ellipse([fx, base - h * 0.03, fx + fw, base + h * 0.07], fill=rnd.randint(40, 95))
            fog = fog.filter(ImageFilter.GaussianBlur(h * 0.035))
            img.paste(Image.new("RGB", (w, h), mix(haze, accent, 0.5) if dark else bg), (0, 0), fog)
            d = ImageDraw.Draw(img)

    if key == "ill_stone":
        sw, sh = w * 0.42, h * 0.56
        x, base = (w - sw) / 2, h * 0.93
        col = mix(rgb(pal["stone"]), deep, 0.35)
        shadow = Image.new("L", (w, h), 0)
        ImageDraw.Draw(shadow).ellipse([x - sw * 0.2, base - 20, x + sw * 1.2, base + 50], fill=170)
        img.paste(Image.new("RGB", (w, h), mix(deep, (0, 0, 0), 0.5)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(26)))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([x, base - sh, x + sw, base], radius=sw / 2, fill=col)
        d.rectangle([x, base - sh * 0.55, x + sw, base + 30], fill=col)
        d.arc([x + 4, base - sh + 4, x + sw - 4, base - sh + sw - 4], 180, 360, fill=mix(col, ink, 0.35), width=5)
        eng = mix(col, deep, 0.75)
        f1, f2 = font("IBMPlexMono-Regular.ttf", int(sw * 0.07)), font("InstrumentSerif-Regular.ttf", int(sw * 0.5))
        d.text((w / 2, base - sh * 0.72), "HERE LIES", font=f1, fill=eng, anchor="mm")
        d.text((w / 2, base - sh * 0.42), "$", font=f2, fill=eng, anchor="mm")
        d.line([x + sw * 0.25, base - sh * 0.2, x + sw * 0.75, base - sh * 0.2], fill=eng, width=3)
    return _finish(img, seed, vignette=0.6 if dark else 0.18)


def paint_abstract(key: str, w: int, h: int, pal: dict, seed: int) -> Image.Image:
    rnd = random.Random(f"{key}:{seed}")
    bg, accent, accent2, ink = (rgb(pal[k]) for k in ("bg", "accent", "accent2", "ink"))
    img = _gradient(w, h, [(0, mix(bg, accent2, 0.35)), (1, bg)])
    for _ in range(4):
        _glow(img, rnd.uniform(0, w), rnd.uniform(0, h), min(w, h) * rnd.uniform(0.25, 0.5), rnd.choice([accent, accent2]), 0.4)
    d = ImageDraw.Draw(img)
    cx, cy = w * rnd.uniform(0.3, 0.7), h * rnd.uniform(0.35, 0.65)
    for i in range(1, 9):
        r = min(w, h) * 0.09 * i
        d.arc([cx - r, cy - r, cx + r, cy + r], rnd.uniform(0, 360), rnd.uniform(0, 360) + 200, fill=mix(ink, accent, i / 9), width=2)
    return _finish(img, seed, vignette=0.4 if lum(bg) < 0.4 else 0.12)


def _title(img: Image.Image, title: str, kicker: str, pal: dict, face: dict | None = None) -> Image.Image:
    face = face or {"file": "InstrumentSerif-Regular.ttf", "scale": 1}
    w, h = img.size
    ink, accent, bg = rgb(pal["ink"]), rgb(pal["accent"]), rgb(pal["bg"])
    dark = lum(bg) < 0.4
    shade = Image.new("L", (1, h))
    for y in range(h):
        shade.putpixel((0, y), int(215 * max(0, (y / h - 0.3) / 0.7) ** 1.3))
    img.paste(Image.new("RGB", (w, h), bg if dark else rgb(pal["surface"])), (0, 0), shade.resize((w, h)))
    d = ImageDraw.Draw(img)
    size = int(w * 0.125 * face["scale"])
    words, lines, cur = title.split(), [], ""
    f = font(face["file"], size)
    if face["file"] == "Syne.ttf":
        f.set_variation_by_axes([700])
    for word in words:
        trial = f"{cur} {word}".strip()
        if d.textlength(trial, font=f) > w * 0.86 and cur:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    lines.append(cur)
    y = h * 0.93 - len(lines) * size * 0.95
    d.text((w * 0.07, y - size * 0.32), kicker.upper(), font=font("IBMPlexMono-Regular.ttf", int(w * 0.021)), fill=accent)
    for line in lines:
        d.text((w * 0.07, y), line, font=f, fill=ink)
        y += size * 0.95
    return img


def generate(key: str, aspect: str, pal: dict, seed: int, out: Path, scene: str, title: str = "", kicker: str = "", face: dict | None = None) -> dict:
    w, h = SIZES.get(aspect, SIZES["16:9"])
    painter = paint_graveyard if scene == "graveyard" else paint_abstract
    base_key = "hero" if key in ("thumbnail", "social") else key
    img = painter(base_key, w, h, pal, seed)
    if key in ("thumbnail", "social"):
        img = _title(img, title, kicker, pal, face)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=88)
    return {"width": w, "height": h, "seed": seed, "scene": scene, "generator": "vybe.media_mock"}
