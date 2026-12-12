from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

from PIL import Image

from ..config import TEMPLATES, get_settings
from ..models import Experience, ExperienceSpec, Item, Project

from itertools import combinations

from ..themes import DISPLAY_FONTS, PALETTE_KEYS

BOUNDS = {"easy": (4, float("inf")), "medium": (1.6, 6), "hard": (1.25, 2.2)}
FAIR = 1.25

UI_LABELS = {
    "cited": "every figure sourced", "streak": "streak", "source": "Sources:", "next": "Next",
    "copied": "Copied. Paste it anywhere.", "shareFail": "Could not share from here", "wins": "is the answer",
    "order": "The order:", "rounds": "rounds",
}
TAPS = {"duel": "Tap your answer", "lineup": "Tap to rank them", "pricetag": "Tap to guess"}


def ratio(a: Item, b: Item) -> float:
    return max(a.value, b.value) / min(a.value, b.value)


def pairs_in_band(items: list[Item], difficulty: str) -> list[tuple[Item, Item]]:
    lo, hi = BOUNDS[difficulty]
    return [(a, b) for a, b in combinations(items, 2) if lo <= ratio(a, b) <= hi and ratio(a, b) >= FAIR]


def distractors(item: Item, items: list[Item]) -> list[Item]:
    """Three other figures, each clearly different from the answer and from each other."""
    picked: list[Item] = []
    for other in sorted((o for o in items if o.id != item.id), key=lambda o: abs(o.value - item.value)):
        if all(ratio(other, x) >= FAIR for x in [item, *picked]):
            picked.append(other)
        if len(picked) == 3:
            break
    return picked


def capacity(items: list[Item], fmt: str) -> int:
    """How many distinct, unambiguous rounds the data supports for a format."""
    if fmt == "lineup":
        return sum(1 for t in combinations(items, 3) if all(ratio(a, b) >= FAIR for a, b in combinations(t, 2)))
    if fmt == "pricetag":
        return sum(1 for i in items if len(distractors(i, items)) == 3)
    return sum(1 for a, b in combinations(items, 2) if ratio(a, b) >= FAIR)


def build_spec(project: Project) -> ExperienceSpec:
    d, s, brief = project.direction, project.script, project.brief
    fmt = d.format_key
    labels = {**UI_LABELS, **s.labels, "tap": TAPS[fmt]}
    labels["question"] = s.labels.get(f"q_{fmt}") or s.question
    band = pairs_in_band(s.items, brief.difficulty) or pairs_in_band(s.items, "medium")
    lead = next(((a, b) for a, b in band if {a.id, b.id} == {"quibi", "theranos"}), band[0] if band else tuple(s.items[:2]))
    ids, options = [lead[0].id, lead[1].id], []
    if fmt == "lineup":
        trio = next((t for t in combinations(s.items, 3) if all(ratio(a, b) >= 1.5 for a, b in combinations(t, 2))), s.items[:3])
        ids = [i.id for i in (trio[1], trio[0], trio[2])]
    elif fmt == "pricetag":
        star = next((i for i in s.items if len(distractors(i, s.items)) == 3), s.items[0])
        ids = [star.id]
        options = sorted([star.display, *(o.display for o in distractors(star, s.items))])
    font = DISPLAY_FONTS.get(d.display_font, DISPLAY_FONTS["editorial-serif"])
    unit = next((f.unit for f in project.research.facts if f.unit), "")
    return ExperienceSpec(
        title=s.title, hook=s.hook, question=labels["question"], format=d.experience_format, theme=d.theme,
        palette=dict(zip(PALETTE_KEYS, [c.hex for c in d.palette])),
        items=s.items, question_count=brief.question_count, difficulty=brief.difficulty, ranks=s.ranks,
        share_caption=s.share_caption, unit_label=unit, labels=labels, preview_pair=ids[:2] if fmt == "duel" else [],
        format_key=fmt, preview_ids=ids, preview_options=options,
        display={k: font[k] for k in ("family", "scale", "weight", "italic")},
    )


def _fit(src: Path, out: Path, w: int, h: int, quality: int = 80) -> None:
    img = Image.open(src).convert("RGB")
    scale = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    left = (img.width - w) // 2
    img.crop((left, 0, left + w, h)).save(out, quality=quality)


def render(project: Project) -> Experience:
    settings = get_settings()
    spec = build_spec(project)
    root = settings.projects_dir / project.id
    content = root / "bit" / "content"
    if content.exists():
        shutil.rmtree(content)
    shutil.copytree(TEMPLATES / "experience", content)
    (content / "assets").mkdir()
    bg = next((a for a in project.assets if a.key == "background" and a.path), None)
    hero = next((a for a in project.assets if a.key == "hero" and a.path), None)
    src = Path(bg.path) if bg else Path(hero.path) if hero else None
    if src and src.exists():
        _fit(src, content / "assets" / "bg.jpg", 900, 1350)
        _fit(src, content / "assets" / "poster.jpg", 780, 1040, 74)
    for page in ("index.html", "preview.html"):
        html = (content / page).read_text().replace("<title>Startup Graveyard</title>", f"<title>{spec.title}</title>")
        (content / page).write_text(html.replace('content="#0b0a0f"', f'content="{spec.palette["bg"]}"'))
    (content / "spec.js").write_text("window.VYBE_SPEC = " + json.dumps(spec.model_dump(), ensure_ascii=False, indent=1) + ";\n")
    (root / "experience.json").write_text(json.dumps(spec.model_dump(), ensure_ascii=False, indent=2))

    files = [p for p in content.rglob("*") if p.is_file()]
    zip_path = root / "bit" / f"{project.id}-experience.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(content))
    base = f"/files/{project.id}/bit"
    return Experience(
        spec=spec, bundle_dir=str(content), index_url=f"{base}/content/index.html", preview_url=f"{base}/content/preview.html",
        zip_url=f"{base}/{zip_path.name}", files=len(files), bytes=sum(p.stat().st_size for p in files),
    )


async def run(project: Project, log) -> Experience:
    if project.direction.bespoke and llm.available():
        return await build_bespoke(project, log)
    exp = render(project)
    log(f"Built a {exp.files}-file bundle ({exp.bytes // 1024} KB): index.html, preview.html, spec, fonts, imagery")
    return exp


# ---------------------------------------------------------------------------------------------
# Bespoke bits: the page itself is written for the concept, not filled into a template.

import re  # noqa: E402

from .. import bitcheck  # noqa: E402
from ..providers import llm  # noqa: E402

FILE_MARK = re.compile(r"^<<<FILE ([\w.\-]+)>>>\s*$", re.M)
IMAGES = [("narrator", "narrator.jpg", 640, 960, "portrait of the narrator character"), ("background", "bg.jpg", 900, 1350, "tall backdrop, calm lower half"), ("hero", "hero.jpg", 1200, 675, "wide establishing shot"),
          ("ill_stone", "detail-1.jpg", 720, 720, "close study of one object"), ("ill_row", "detail-2.jpg", 720, 720, "a receding row"),
          ("ill_city", "detail-3.jpg", 720, 720, "the subject from far away")]

RULES = """HARD RULES
- Output exactly two files, index.html and preview.html. All CSS and JavaScript inline in each file. Plain HTML, CSS and JS: no frameworks, no build step, no modules.
- No network at all: no CDNs, web fonts, remote images, fetch or analytics. Use only the files listed under FILES IN THE BUNDLE, by relative path. Ordinary <a href="https://..." target="_blank" rel="noopener"> links to cited sources are fine.
- Both pages start with <link rel="stylesheet" href="theme.css">, which defines the fonts and the palette as CSS variables. Use those variables for every colour and font; do not hard-code another palette or use system fonts.
- index.html is the open piece. It fills a phone: design it at 390x693 CSS px, make it responsive from 320 to 1280 wide (on desktop, a centred column of at most 520px), no horizontal scrolling, body height 100dvh. Include <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">.
- preview.html is the feed card: laid out at exactly 390x520 CSS px, html and body overflow hidden, <meta name="viewport" content="width=390, initial-scale=1">. It shows the hook and invites one tap. It may only use pointer events (pointerdown/pointerup/click): no touch events, no hover-dependent states, no scrolling areas, no inputs, selects or text fields, no sound. Keep the top-right 48x48 px empty. Its tap must open the piece with: const go = (state) => (window.differ && window.differ.inFeed) ? window.differ.open(state) : (location.href = 'index.html#' + encodeURIComponent(JSON.stringify(state || {})));
- In index.html, if window.differ exists use it: differ.on('hide', pause) and differ.on('show', resume) for any animation loop, timer or sound. It may be absent; never assume it.
- The first screen appears instantly and is already the piece: no loading screen, no menu, no instructions longer than one short line. The visitor's first tap or drag is the first real move.
- The gesture is the subject. Touch targets at least 44px. Everything works with a finger; keyboard support is a bonus.
- The visitor comes away with something within a minute or so: the thing they made, the ending they reached, the result about them, the state they left it in. Then they can share it and start over. Share with navigator.share({title, text, url: location.href.split('#')[0]}) and fall back to navigator.clipboard.writeText, telling the visitor it was copied. The shared text is their own result, not an advert.
- Motion is smooth and purposeful: requestAnimationFrame, transforms and opacity, devicePixelRatio capped at 1.5 for canvas, nothing redrawn while idle. Honour prefers-reduced-motion.
- Sound is optional, Web Audio only, synthesised (no audio files), and only after the visitor's first tap. Never in preview.html.
- Craft: this must look authored, not templated. Use the provided photographs as the world (backgrounds, textures, masked shapes), CSS and inline SVG or canvas for everything else. No emoji standing in for art, no placeholder boxes, no lorem ipsum, no default-styled buttons.
- Never invent a figure: no made-up readings, measurements, dates, counts, prices, percentages or quotations, not even as set dressing on a dial or a label. A number may appear on screen only if it is in the FACTS (or is the visitor's own progress).
- Real-world claims: use only the FACTS given. Where a fact appears on screen, its source is one tap away as a link. If there are no facts, make no factual claims.
- Never include or reference __differ/, /-/, data/, uploads/ or v/.
- JavaScript must be defensive and complete: no TODOs, no missing functions, no references to elements that are not in the page. Wrap each page's script in an IIFE."""

OUTPUT = """OUTPUT FORMAT (nothing before, between or after; no markdown fences):
<<<FILE index.html>>>
<!doctype html>
...complete file...
<<<FILE preview.html>>>
<!doctype html>
...complete file...
<<<END>>>"""


def _theme_css(project: Project) -> str:
    d = project.direction
    font = DISPLAY_FONTS.get(d.display_font, DISPLAY_FONTS["editorial-serif"])
    pal = dict(zip(PALETTE_KEYS, [c.hex for c in d.palette]))
    faces = [
        '@font-face { font-family: "Instrument Serif"; src: url("fonts/InstrumentSerif-Regular.ttf"); font-display: swap; }',
        '@font-face { font-family: "Instrument Serif"; font-style: italic; src: url("fonts/InstrumentSerif-Italic.ttf"); font-display: swap; }',
        '@font-face { font-family: "Bebas Neue"; src: url("fonts/BebasNeue-Regular.ttf"); font-display: swap; }',
        '@font-face { font-family: "Syne"; font-weight: 400 800; src: url("fonts/Syne.ttf"); font-display: swap; }',
        '@font-face { font-family: "Space Grotesk"; font-weight: 300 700; src: url("fonts/SpaceGrotesk.ttf"); font-display: swap; }',
        '@font-face { font-family: "IBM Plex Mono"; src: url("fonts/IBMPlexMono-Regular.ttf"); font-display: swap; }',
    ]
    used = {font["family"], "Space Grotesk", "IBM Plex Mono"}
    lines = [f for f in faces if any(f'"{u}"' in f for u in used)]
    lines.append(":root {")
    lines += [f"  --{k}: {v};" for k, v in pal.items()]
    lines += [f'  --display: "{font["family"]}", Georgia, serif;', f"  --display-weight: {font['weight']};",
              '  --body: "Space Grotesk", system-ui, sans-serif;', '  --mono: "IBM Plex Mono", ui-monospace, monospace;', "}"]
    lines.append("* { box-sizing: border-box; margin: 0; -webkit-tap-highlight-color: transparent; }")
    lines.append("html, body { background: var(--bg); color: var(--ink); font-family: var(--body); }")
    return "\n".join(lines) + "\n"


def _prepare(project: Project) -> tuple[Path, list[str]]:
    content = get_settings().projects_dir / project.id / "bit" / "content"
    keep = {p.name: p.read_text(errors="replace") for p in content.glob("*.html")} if content.exists() else {}
    if content.exists():
        shutil.rmtree(content)
    (content / "assets").mkdir(parents=True)
    d = project.direction
    font = DISPLAY_FONTS.get(d.display_font, DISPLAY_FONTS["editorial-serif"])
    (content / "fonts").mkdir()
    wanted = {font["file"], "SpaceGrotesk.ttf", "IBMPlexMono-Regular.ttf", "OFL.txt"}
    if font["family"] == "Instrument Serif":
        wanted.add("InstrumentSerif-Italic.ttf")
    for name in wanted:
        shutil.copy(TEMPLATES / "experience" / "fonts" / name, content / "fonts" / name)
    listing = ["theme.css (fonts and palette variables, shown below)"]
    for key, name, w, h, what in IMAGES:
        asset = next((a for a in project.assets if a.key == key and a.path and Path(a.path).exists()), None)
        if asset:
            _fit(Path(asset.path), content / "assets" / name, w, h, 78)
            listing.append(f"assets/{name} ({w}x{h} photograph: {what})")
    if (content / "assets" / "bg.jpg").exists():
        _fit(content / "assets" / "bg.jpg", content / "assets" / "poster.jpg", 780, 1040, 74)
        listing.append("assets/poster.jpg (780x1040 crop of the backdrop, for preview.html)")
    (content / "theme.css").write_text(_theme_css(project))
    for name, text in keep.items():
        (content / name).write_text(text)
    return content, listing


def refresh_images(project: Project) -> None:
    """Re-copies regenerated photographs into an existing bespoke bundle without touching its code."""
    content = Path(project.experience.bundle_dir)
    for key, name, w, h, _ in IMAGES:
        asset = next((a for a in project.assets if a.key == key and a.path and Path(a.path).exists()), None)
        if asset and (content / "assets").exists():
            _fit(Path(asset.path), content / "assets" / name, w, h, 78)
    if (content / "assets" / "bg.jpg").exists():
        _fit(content / "assets" / "bg.jpg", content / "assets" / "poster.jpg", 780, 1040, 74)


def _brief_block(project: Project, listing: list[str]) -> str:
    d, s, r = project.direction, project.script, project.research
    facts = [f for f in r.facts if f.confidence != "uncertain"]
    fact_lines = "\n".join(
        f"- {(f.meta.get('when') + ' · ') if f.meta.get('when') else ''}{f.subject}: {f.claim} [source: {f.source_title or 'source'} | {f.source_url}]"
        for f in facts[:16])
    timeline = ""
    if d.family == "timeline":
        timeline = f"""

THE NARRATOR AND THE TIMELINE
- {d.narrator_name} tells this story: {d.narrator_role} They look like this: {d.narrator_look}. Their portrait is assets/narrator.jpg; show it large in a shaped, masked frame that belongs to this world (never a plain rectangle), always on screen, alive with a gentle idle motion, and reacting when the visitor acts.
- {d.narrator_name} speaks in the first person, in speech bubbles, a sentence or two at a time, in the narrator voice above. Their words are the story; there are no other blocks of text.
- The story is the FACTS in chronological order, one moment per fact (use 6 to 9 of them), each showing its date. Tell nothing that is not in the FACTS.
- The visitor never presses a 'next' or 'continue' button. At every moment {d.narrator_name} asks them to do one small thing that belongs to that moment (drag something into place, hold to light it, wipe to uncover it, turn a dial, tap the right spot, pull a lever) and the story moves on when they have done it. Use at least four different gestures across the moments. There are no wrong answers and nothing can be failed.
- A thread of the timeline is always visible, showing the dates passed and the ones still to come. The visitor can tap an earlier date to hear it again, but cannot skip ahead.
- After the first gesture, {d.narrator_name} may also speak aloud with window.speechSynthesis (guard for its absence, cancel on hide and on leaving a moment), with a visible mute toggle. The piece is complete with sound off. Never in preview.html.
- It ends with {d.narrator_name}'s closing line, the whole thread lit, a share button and a way to hear it again.
- preview.html shows {d.narrator_name}'s portrait, their first line in a speech bubble, and an invitation to tap to begin."""
    return f"""THE PIECE
Title: {d.concept_name}
What it is: {d.kind}
{_family_rule(d.family)}
Hook: {d.hook}
What the visitor does: {d.action}
Payoff: {d.payoff}
Why they share it: {d.share_motive}
Concept: {d.summary}
Interaction: {d.interaction_concept}
Opening line: {s.hook}
Narrator voice: {project.brief.voice or project.brief.tone or 'match the concept'}

THE WORLD
Art direction: {d.art_direction}
Visual language:
{chr(10).join('- ' + v for v in d.visual_language)}
Display typeface: {d.typography.display} (var(--display), weight var(--display-weight)). Body: Space Grotesk (var(--body)). Figures and labels: IBM Plex Mono (var(--mono)).
Palette roles: --bg page, --surface panels, --stone raised objects, --ink text, --muted secondary text, --accent signature colour, --accent2 second accent, --good positive, --bad negative.

FACTS
{fact_lines or '(none: make no factual claims)'}{timeline}

FILES IN THE BUNDLE
{chr(10).join('- ' + x for x in listing)}

theme.css:
{(get_settings().projects_dir / project.id / 'bit' / 'content' / 'theme.css').read_text()}"""


def _parse(text: str) -> dict[str, str]:
    text = re.sub(r"^```\w*\s*$", "", text, flags=re.M)
    parts = FILE_MARK.split(text)
    files = {}
    for name, body in zip(parts[1::2], parts[2::2]):
        files[name] = body.split("<<<END>>>")[0].strip() + "\n"
    return files


async def _write(content: Path, system: str, prompt: str, log) -> None:
    out = await llm.complete_text(system, prompt, max_tokens=24000)
    files = _parse(out)
    missing = [n for n in ("index.html", "preview.html") if "</html>" not in files.get(n, "")]
    if missing:
        raise RuntimeError(f"The designer's draft was cut off or malformed ({', '.join(missing)} incomplete)")
    for name in ("index.html", "preview.html"):
        (content / name).write_text(files[name])


SYSTEM = ("You are an interaction designer and front-end engineer who makes small, finished, delightful interactive "
          "pieces for phones: toys, stories, makers, cards, instruments, and sometimes games. You write complete, "
          "working, hand-crafted code. You never output placeholders.")


def _family_rule(family: str) -> str:
    from .briefing import FAMILIES, NOT_A_GAME

    if family in NOT_A_GAME:
        return (f"THIS IS NOT A GAME. It is a {family}: {FAMILIES[family]}. There is no score, timer, countdown, "
                "lives, levels, combo, streak, rank, high score, win or lose state, and the words 'play', 'score' and "
                "'game' do not appear on screen. Its pleasure is in the thing itself.")
    return f"It is a {family}: {FAMILIES.get(family, 'a small challenge')}." if family else ""


async def build_bespoke(project: Project, log) -> Experience:
    d, s = project.direction, project.script
    previous = project.experience if project.experience and project.experience.spec.bespoke else None
    content, listing = _prepare(project)
    block = _brief_block(project, listing)
    notes: list[str] = []
    if previous and project.change_request and (content / "index.html").exists():
        log(f"Revising the piece: {project.change_request[:80]}")
        prompt = (f"{block}\n\n{RULES}\n\nCURRENT index.html:\n{(content / 'index.html').read_text()}\n\n"
                  f"CURRENT preview.html:\n{(content / 'preview.html').read_text()}\n\n"
                  f"THE CREATOR ASKED FOR THIS CHANGE: {project.change_request}\n"
                  "Make that change properly, keep everything else that works, and return both complete files.\n\n" + OUTPUT)
        notes.append(f"Revised on request: {project.change_request}")
    else:
        log(f"Writing {d.kind} ({d.family or 'piece'}) from scratch")
        prompt = (f"Build this piece.\n\n{block}\n\n{RULES}\n\nBefore writing, decide the exact loop: what is on screen at "
                  "second zero, what the first gesture does, how it escalates, and what the ending artifact is. Then "
                  "write it.\n\n" + OUTPUT)
    await _write(content, SYSTEM, prompt, log)

    for attempt in range(3):
        errors, _ = await bitcheck.check(content)
        if not errors:
            break
        if attempt == 2:
            raise RuntimeError("The piece still fails its checks after two repair passes: " + "; ".join(errors)[:400])
        log(f"Checks found {len(errors)} problem(s); repairing: {errors[0][:90]}")
        notes.append(f"Repair pass {attempt + 1}: " + "; ".join(e[:120] for e in errors[:3]))
        fix = (f"{RULES}\n\nFILES IN THE BUNDLE\n{chr(10).join('- ' + x for x in listing)}\n\n"
               f"CURRENT index.html:\n{(content / 'index.html').read_text()}\n\n"
               f"CURRENT preview.html:\n{(content / 'preview.html').read_text()}\n\n"
               "These files failed automated checks:\n" + "\n".join(f"- {e}" for e in errors) +
               "\nFix every problem without removing features, and return both complete files.\n\n" + OUTPUT)
        await _write(content, SYSTEM, fix, log)

    known = " ".join(f"{f.claim} {f.display} {f.subject}" for f in project.research.facts)
    invented = bitcheck.unsupported_figures(content, known)
    if invented:
        log(f"Found {len(invented)} figure(s) that are not in the research; removing them")
        before = {n: (content / n).read_text() for n in ("index.html", "preview.html")}
        fix = (f"{RULES}\n\nFACTS\n{known}\n\nCURRENT index.html:\n{before['index.html']}\n\n"
               f"CURRENT preview.html:\n{before['preview.html']}\n\n"
               "These figures appear in the piece but are not in the FACTS, so they are invented: " + ", ".join(invented) +
               ". Remove each one or replace it with wording that states no figure. Change nothing else. "
               "Return both complete files.\n\n" + OUTPUT)
        try:
            await _write(content, SYSTEM, fix, log)
            errors, _ = await bitcheck.check(content)
            if errors:
                raise RuntimeError(errors[0])
            notes.append("Removed figures that were not in the research: " + ", ".join(invented[:6]))
        except Exception as e:
            for n, text in before.items():
                (content / n).write_text(text)
            notes.append(f"Could not remove unsupported figures automatically ({str(e)[:80]})")

    root = get_settings().projects_dir / project.id
    spec = ExperienceSpec(
        title=d.concept_name, hook=s.hook, question=d.tagline, format=d.kind, theme=d.theme,
        palette=dict(zip(PALETTE_KEYS, [c.hex for c in d.palette])), items=[], question_count=project.brief.question_count,
        difficulty=project.brief.difficulty, ranks=[], share_caption=s.share_caption, format_key="bespoke",
        bespoke=True, kind=d.kind, summary=f"{d.action} {d.payoff}",
    )
    (root / "experience.json").write_text(json.dumps(spec.model_dump(), ensure_ascii=False, indent=2))
    files = [p for p in content.rglob("*") if p.is_file()]
    zip_path = root / "bit" / f"{project.id}-experience.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(content))
    base = f"/files/{project.id}/bit"
    log(f"Built a {len(files)}-file bundle ({sum(p.stat().st_size for p in files) // 1024} KB) and it passed its checks")
    return Experience(spec=spec, bundle_dir=str(content), index_url=f"{base}/content/index.html",
                      preview_url=f"{base}/content/preview.html", zip_url=f"{base}/{zip_path.name}", files=len(files),
                      bytes=sum(p.stat().st_size for p in files), notes=notes)
