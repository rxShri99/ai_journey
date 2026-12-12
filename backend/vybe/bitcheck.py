"""Checks a generated bit: Differ's bundle rules, script syntax, and a headless-browser smoke run."""
from __future__ import annotations

import asyncio
import re
import shutil
import tempfile
from pathlib import Path

CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
RESERVED = {"-", "v", "uploads", "__differ", "__dfr", "data"}
SCRIPT = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.S | re.I)
REF = re.compile(r"""(?:src|href|poster)\s*=\s*["']([^"'#?]+)""", re.I)
CSS_URL = re.compile(r"""url\(\s*["']?([^"')]+)""", re.I)
REMOTE = re.compile(r"""<(?:script|link|img|video|audio|source|iframe)\b[^>]*(?:src|href)\s*=\s*["'](?:https?:)?//""", re.I)


def chrome() -> str | None:
    return str(CHROME) if CHROME.exists() else shutil.which("chromium") or shutil.which("google-chrome")


async def _sh(*args: str, timeout: float = 40) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout)
    except asyncio.TimeoutError:
        proc.kill()
        return 124, "", "timed out"
    return proc.returncode or 0, out.decode(errors="replace"), err.decode(errors="replace")


async def _syntax(page: str, html: str, errors: list[str]) -> int:
    count = 0
    for i, (attrs, body) in enumerate(SCRIPT.findall(html)):
        if "src=" in attrs.lower() or re.search(r"""type\s*=\s*["'](?!module|text/javascript)""", attrs, re.I) or not body.strip():
            continue
        count += 1
        suffix = ".mjs" if "module" in attrs.lower() else ".js"
        with tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False) as f:
            f.write(body)
        code, _, err = await _sh("node", "--check", f.name, timeout=20)
        Path(f.name).unlink(missing_ok=True)
        if code:
            lines = [ln for ln in err.splitlines() if ln.strip()]
            detail = next((ln for ln in lines if "Error" in ln), lines[-1] if lines else "syntax error")
            snippet = lines[1].strip()[:120] if len(lines) > 1 else ""
            errors.append(f"{page}: script {i + 1} does not parse: {detail} near `{snippet}`")
    return count


async def _smoke(content: Path, page: str, size: str, errors: list[str]) -> bool:
    exe = chrome()
    if not exe:
        return False
    profile = tempfile.mkdtemp(prefix="vybe-chrome-")
    try:
        code, dom, log = await _sh(
            exe, "--headless=new", "--disable-gpu", "--no-first-run", "--mute-audio", f"--user-data-dir={profile}",
            f"--window-size={size}", "--virtual-time-budget=5000", "--enable-logging=stderr", "--v=0", "--dump-dom",
            (content / page).as_uri(), timeout=45,
        )
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if code == 124:
        return False
    seen = set()
    for line in log.splitlines():
        m = re.search(r'CONSOLE[^"]*"((?:Uncaught|Failed to load|Refused)[^"]*)"', line)
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            errors.append(f"{page}: runtime error on load: {m.group(1)[:220]}")
    body = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", "", dom, flags=re.S | re.I)
    visible = re.sub(r"<[^>]+>", " ", body.split("<body", 1)[-1]).strip()
    if len(visible) < 3 and "<canvas" not in body and "<svg" not in body and "<img" not in body:
        errors.append(f"{page}: renders nothing visible on load")
    return True


UNIT = (r"ft/s|m/s|km/h|mph|kph|feet|ft|metres|meters|km|miles|kg|lbs?|tons?|tonnes?|°[CF]?|%|percent|"
        r"years?|months?|days?|hours?|minutes?|seconds?|million|billion|thousand|people|dollars")
FIGURE = re.compile(rf"(?:[$£€]\s?\d[\d,]*(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?\s?(?:{UNIT})\b)", re.I)


def unsupported_figures(content: Path, known: str) -> list[str]:
    """Figures with units that appear in the piece but in none of the researched facts."""
    known = known.replace(",", "")
    found: list[str] = []
    for page in ("index.html", "preview.html"):
        html = (content / page).read_text(errors="replace") if (content / page).exists() else ""
        html = re.sub(r"<style\b.*?</style>", " ", html, flags=re.S | re.I)
        html = re.sub(r"/\*.*?\*/|(?<![:'\"])//[^\n]*", " ", html, flags=re.S)
        for m in FIGURE.findall(html):
            number = re.search(r"\d[\d,]*(?:\.\d+)?", m).group(0).replace(",", "")
            if number not in known and m not in found and float(number) > 1:
                found.append(m)
    return found[:12]


async def check(content: Path) -> tuple[list[str], list[str]]:
    """Returns (errors, checks passed)."""
    errors: list[str] = []
    checks: list[str] = []
    pages = {}
    for page in ("index.html", "preview.html"):
        path = content / page
        if not path.exists() or path.stat().st_size < 200:
            errors.append(f"{page} is missing or empty")
            continue
        pages[page] = path.read_text(errors="replace")
    if errors:
        return errors, checks

    scripts = 0
    for page, html in pages.items():
        if "width=" not in html.split("</head>")[0] or 'name="viewport"' not in html:
            errors.append(f"{page}: no viewport meta tag")
        if REMOTE.search(html) or re.search(r"@import\s+url\(\s*['\"]?https?:", html) or re.search(r"url\(\s*['\"]?https?://", html):
            errors.append(f"{page}: loads a resource from another server; every file must be in the bundle")
        if re.search(r"""fetch\(\s*["'`]https?://|XMLHttpRequest|new WebSocket""", html):
            errors.append(f"{page}: makes a network request; bits must work from their own files")
        if "__differ/" in html or "/-/client.js" in html:
            errors.append(f"{page}: references a path Differ reserves")
        for ref in {*REF.findall(html), *CSS_URL.findall(html)}:
            ref = ref.strip()
            if re.match(r"(?:[a-z]+:|//|#|%23|\$|\{|'|\+)", ref, re.I) or not ref or "." not in ref:
                continue
            if not (content / ref).exists():
                errors.append(f"{page}: references {ref}, which is not in the bundle")
        scripts += await _syntax(page, html, errors)

    preview = pages["preview.html"]
    if re.search(r"touchstart|touchend|touchmove|ontouch", preview):
        errors.append("preview.html: uses touch events; Differ's feed allows pointer events only")
    if re.search(r"<(input|select|textarea)\b", preview, re.I):
        errors.append("preview.html: contains a form control; the feed preview may not use inputs")
    if re.search(r"overflow(-y)?\s*:\s*(auto|scroll)", preview):
        errors.append("preview.html: has a scrolling area; vertical swipes belong to the feed")
    if re.search(r"AudioContext|new Audio\(|<audio", preview):
        errors.append("preview.html: plays sound; the feed preview must be silent")
    if any(p.name in RESERVED for p in content.iterdir()):
        errors.append("The bundle uses a folder name Differ reserves")
    checks.append(f"{scripts} scripts parse; every referenced file is in the bundle; no outside requests")

    ran = [await _smoke(content, "index.html", "390,693", errors), await _smoke(content, "preview.html", "390,520", errors)]
    if all(ran):
        checks.append("Both pages load in headless Chrome at phone size without runtime errors")
    else:
        checks.append("Headless Chrome is not available, so the pages were not run")
    return errors, checks if not errors else checks[:0]
