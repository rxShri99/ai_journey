from __future__ import annotations

from .models import PaletteColor, Typography

THEMES: dict[str, dict] = {
    "noir-editorial": {
        "label": "Noir editorial",
        "keywords": ["dark", "cinematic", "documentary", "investigative", "premium", "noir", "editorial"],
        "palette": {
            "bg": "#0b0a0f",
            "surface": "#17151d",
            "stone": "#2a2733",
            "ink": "#f1ecf7",
            "muted": "#9a93a8",
            "accent": "#9d7bd8",
            "accent2": "#5b4a80",
            "good": "#b9f0c3",
            "bad": "#ff7d7d",
        },
        "names": {
            "bg": "Vault black",
            "surface": "Charcoal",
            "stone": "Slate",
            "ink": "Bone",
            "muted": "Ash",
            "accent": "Mourning violet",
            "accent2": "Bruise",
            "good": "Verified green",
            "bad": "Burn red",
        },
        "art": "Night exterior, a single cold moon as key light, violet haze between layers, film grain, deep vignette.",
        "colour": "Strictly monochrome violet: black, charcoal and muted purple with lavender highlights, no blue, no teal, no green.",
        "pano_query": "dark cinematic editorial, investigative documentary, oversized serif headline, black and purple",
    },
    "neon-arcade": {
        "label": "Neon arcade",
        "keywords": ["neon", "arcade", "retro", "game", "competitive", "playful", "synthwave"],
        "palette": {
            "bg": "#07061a",
            "surface": "#141033",
            "stone": "#231a55",
            "ink": "#f4f1ff",
            "muted": "#9b94c9",
            "accent": "#ff4fd8",
            "accent2": "#35e0ff",
            "good": "#7dffb0",
            "bad": "#ff6b6b",
        },
        "names": {
            "bg": "CRT black",
            "surface": "Cabinet",
            "stone": "Grid indigo",
            "ink": "Phosphor",
            "muted": "Dim",
            "accent": "Hot magenta",
            "accent2": "Laser cyan",
            "good": "Bonus green",
            "bad": "Game over",
        },
        "art": "Midnight arcade glow, magenta rim light against cyan haze, scanline texture, hard silhouettes.",
        "colour": "Near-black indigo with hot magenta and laser cyan neon accents only.",
        "pano_query": "neon arcade retro game interface, magenta and cyan on black, bold display type",
    },
    "paper-archive": {
        "label": "Paper archive",
        "keywords": ["archive", "paper", "vintage", "warm", "newspaper", "history", "print", "light"],
        "palette": {
            "bg": "#efe7d8",
            "surface": "#e4d9c4",
            "stone": "#cdbfa5",
            "ink": "#1d1a16",
            "muted": "#6e6557",
            "accent": "#8c2f23",
            "accent2": "#c9a34a",
            "good": "#2f6b3c",
            "bad": "#a3261b",
        },
        "names": {
            "bg": "Newsprint",
            "surface": "Folder",
            "stone": "Card",
            "ink": "Press black",
            "muted": "Pencil",
            "accent": "Oxblood",
            "accent2": "Brass",
            "good": "Ledger green",
            "bad": "Stamp red",
        },
        "art": "Overcast daylight on paper stock, oxblood stamps, halftone grain, clipped archive photographs.",
        "colour": "Cream newsprint, press black and oxblood red, one ink colour, no saturated colours.",
        "pano_query": "newspaper archive editorial print, cream paper, serif headline, oxblood accent",
    },
}

DEFAULT_THEME = "noir-editorial"

DISPLAY_FONTS: dict[str, dict] = {
    "editorial-serif": {"family": "Instrument Serif", "file": "InstrumentSerif-Regular.ttf", "scale": 1, "weight": 400,
                        "italic": "Instrument Serif", "note": "Oversized serif headlines set tight"},
    "poster-condensed": {"family": "Bebas Neue", "file": "BebasNeue-Regular.ttf", "scale": 1.02, "weight": 400,
                         "italic": "Space Grotesk", "note": "Tall condensed capitals, poster scale"},
    "modern-wide": {"family": "Syne", "file": "Syne.ttf", "scale": 0.66, "weight": 700,
                    "italic": "Space Grotesk", "note": "Wide, heavy grotesque with character"},
}
THEME_FONT = {"noir-editorial": "editorial-serif", "neon-arcade": "poster-condensed", "paper-archive": "editorial-serif"}
PALETTE_KEYS = ["bg", "surface", "stone", "ink", "muted", "accent", "accent2", "good", "bad"]
ROLES = {
    "bg": "background", "surface": "cards and panels", "stone": "raised objects", "ink": "text",
    "muted": "secondary text", "accent": "primary accent", "accent2": "secondary accent",
    "good": "correct answer", "bad": "wrong answer",
}


def typography(font_key: str) -> Typography:
    f = DISPLAY_FONTS.get(font_key, DISPLAY_FONTS["editorial-serif"])
    return Typography(display=f["family"], body="Space Grotesk", mono="IBM Plex Mono",
                      notes=f"{f['note']}, grotesk for interface copy, mono for figures, dates and sources.")


def _rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _hex(c) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def _mix(a: str, b: str, t: float) -> str:
    x, y = _rgb(a), _rgb(b)
    return _hex([x[i] + (y[i] - x[i]) * t for i in range(3)])


def contrast(a: str, b: str) -> float:
    def rel(c):
        return sum(k * ((v / 255 / 12.92) if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4)
                   for k, v in zip((0.2126, 0.7152, 0.0722), _rgb(c)))

    hi, lo = sorted((rel(a), rel(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def repair_palette(raw: dict[str, str]) -> dict[str, str] | None:
    """Keeps a generated palette's character but guarantees the game stays readable."""
    import re

    if not all(re.fullmatch(r"#[0-9a-fA-F]{6}", raw.get(k, "")) for k in PALETTE_KEYS):
        return None
    p = {k: raw[k].lower() for k in PALETTE_KEYS}
    dark = contrast(p["bg"], "#ffffff") > contrast(p["bg"], "#000000")
    pole = "#ffffff" if dark else "#000000"
    for surface in ("bg", "stone"):
        t = 0.0
        while contrast(p["ink"], p[surface]) < 7 and t < 1:
            t += 0.1
            p["ink"] = _mix(p["ink"], pole, t)
    if contrast(p["ink"], p["stone"]) < 7:
        p["stone"] = _mix(p["bg"], pole, 0.1)
    for key, need in (("muted", 3.6), ("good", 4.5), ("bad", 4.5), ("accent", 3.2)):
        t = 0.0
        while contrast(p[key], p["stone"]) < need and t < 1:
            t += 0.1
            p[key] = _mix(raw[key].lower(), pole, t)
    return p

TYPOGRAPHY = Typography(
    display="Instrument Serif",
    body="Space Grotesk",
    mono="IBM Plex Mono",
    notes="Oversized serif headlines set tight, grotesk for interface copy, mono for figures, dates and sources.",
)


def pick_theme(text: str, requested: str = "auto") -> str:
    if requested in THEMES:
        return requested
    text = text.lower()
    scores = {k: sum(w in text for w in t["keywords"]) for k, t in THEMES.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else DEFAULT_THEME


def palette_colors(theme: str) -> list[PaletteColor]:
    t = THEMES[theme]
    roles = {
        "bg": "background",
        "surface": "cards and panels",
        "stone": "raised objects",
        "ink": "text",
        "muted": "secondary text",
        "accent": "primary accent",
        "accent2": "secondary accent",
        "good": "correct answer",
        "bad": "wrong answer",
    }
    return [PaletteColor(name=t["names"][k], hex=v, role=roles[k]) for k, v in t["palette"].items()]


def custom_palette_colors(palette: dict[str, str], names: dict[str, str]) -> list[PaletteColor]:
    return [PaletteColor(name=names.get(k) or ROLES[k].title(), hex=palette[k], role=ROLES[k]) for k in PALETTE_KEYS]
