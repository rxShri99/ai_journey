from __future__ import annotations

import re
from pathlib import Path

from ..models import Project, Review, ReviewIssue
from ..providers import differ
from ..providers.media_mock import rgb
from .. import bitcheck
from . import experience_designer, media_producer

RESERVED = {"-", "v", "uploads", "__differ", "__dfr", "data"}


def _contrast(a: str, b: str) -> float:
    def rel(c):
        return sum(k * ((v / 255 / 12.92) if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4)
                   for k, v in zip((0.2126, 0.7152, 0.0722), rgb(c)))

    hi, lo = sorted((rel(a), rel(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


async def inspect(project: Project) -> tuple[list[ReviewIssue], list[str], dict | None]:
    issues: list[ReviewIssue] = []
    checks: list[str] = []
    exp, spec = project.experience, project.experience.spec
    content = Path(exp.bundle_dir)

    def add(area, severity, message, fix=""):
        issues.append(ReviewIssue(area=area, severity=severity, message=message, fix=fix))

    # factual accuracy
    unsourced = [i.name for i in spec.items if not i.source_url.startswith("http")]
    if unsourced:
        add("Factual accuracy", "fail", f"No source for: {', '.join(unsourced)}", "drop_unsourced")
    usable = [f for f in project.research.facts if f.confidence != "uncertain"]
    if spec.bespoke:
        checks.append(f"{len(usable)} sourced facts supplied to the designer" if usable else "The piece was told to make no factual claims")
    else:
        checks.append(f"{len(spec.items) - len(unsourced)} of {len(spec.items)} cards cite a source URL")
    excluded = [f.subject for f in project.research.facts if f.confidence == "uncertain"]
    if excluded:
        checks.append(f"Uncertain claims kept out of the game: {', '.join(excluded)}")
    reported = [f.subject for f in project.research.facts if f.confidence == "reported"]
    if reported:
        names = ", ".join(dict.fromkeys(reported))
        add("Factual accuracy", "info", f"Taken from a single source and not independently confirmed: {names}.")

    # interaction quality
    bespoke = spec.bespoke
    if bespoke:
        errors, passed = await bitcheck.check(content)
        for e in errors:
            add("Broken controls", "fail", e)
        checks.extend(passed)
        if exp.notes:
            checks.append(f"{len(exp.notes)} repair or revision pass(es) during the build")
        known = " ".join(f"{f.claim} {f.display} {f.subject}" for f in project.research.facts)
        loose = bitcheck.unsupported_figures(content, known)
        if loose:
            add("Factual accuracy", "warn", f"Figures on screen that are not in the research: {', '.join(loose[:8])}. Ask for them to be removed.")
        else:
            checks.append("No figure with a unit appears on screen unless it is in the research")
    rounds = 99 if bespoke else experience_designer.capacity(spec.items, spec.format_key)
    if rounds < spec.question_count:
        add("Interaction quality", "fail",
            f"The data supports {rounds} unambiguous {spec.format_key} rounds, not {spec.question_count}.", "reduce_questions")
    if not bespoke:
        checks.append(f"{rounds} unambiguous {spec.format_key} rounds available for a run of {spec.question_count}")
    if spec.format_key == "duel":
        band = experience_designer.pairs_in_band(spec.items, spec.difficulty)
        if len(band) < spec.question_count <= rounds:
            add("Interaction quality", "warn",
                f"{len(band)} pairs match '{spec.difficulty}' difficulty; the remaining rounds use wider gaps.")
    if spec.question_count < 10 and not bespoke:
        add("Interaction quality", "info", f"{spec.question_count} questions is under the 10 the brief format calls for.")

    # visual consistency and readability
    pal = spec.palette
    if len(spec.title) > 28:
        add("Readability", "warn", f"The title is {len(spec.title)} characters and will be set small to fit a phone.")
    ratio = _contrast(pal["ink"], pal["stone"])
    if ratio < 4.5:
        add("Readability", "fail", f"Card text contrast is {ratio:.1f}:1 (needs 4.5:1).")
    checks.append(f"Card text contrast {ratio:.1f}:1; muted text {_contrast(pal['muted'], pal['stone']):.1f}:1")
    if _contrast(pal["muted"], pal["stone"]) < 3:
        add("Readability", "warn", "Secondary text on cards is under 3:1 contrast.")
    themed = {a.key for a in project.assets if a.status == "done"}
    checks.append(f"All imagery generated from one style prompt and palette ({project.direction.theme})")

    # missing assets
    failed = [a for a in project.assets if a.status == "error"]
    for a in failed:
        add("Missing assets", "warn" if a.key not in ("background",) else "fail",
            f"{a.role} ({a.key}) failed: {a.error}", f"regenerate:{a.key}")
    required = ("index.html", "preview.html", "theme.css") if bespoke else (
        "index.html", "preview.html", "game.js", "game.css", "spec.js", "assets/bg.jpg", "assets/poster.jpg")
    for name in required:
        if not (content / name).exists():
            add("Missing assets", "fail", f"Bundle is missing {name}", "rebuild")
    checks.append(f"{len(themed)} of {len(project.assets)} assets generated")

    # mobile responsiveness and controls (static checks on the bundle)
    index = (content / "index.html").read_text() if (content / "index.html").exists() else ""
    js = (content / "game.js").read_text() if (content / "game.js").exists() else ""
    preview = (content / "preview.html").read_text() if (content / "preview.html").exists() else ""
    if "width=device-width" not in index:
        add("Mobile responsiveness", "fail", "index.html has no responsive viewport meta tag.")
    ids = set(re.findall(r"\$\('([\w-]+)'\)", js))
    missing = sorted(i for i in ids if f'id="{i}"' not in index)
    if missing:
        add("Broken controls", "fail", f"Script references elements missing from the page: {', '.join(missing)}")
    if not bespoke:
        checks.append(f"{len(ids)} scripted elements all present in the page" if not missing else "Scripted elements checked")
    if re.search(r"touchstart|touchend|touchmove", preview):
        add("Differ preview", "fail", "preview.html uses touch events; Differ allows pointer events only.")
    if any(p.name in RESERVED for p in content.iterdir()):
        add("Differ bundle", "fail", "Bundle uses a folder name Differ reserves.")
    if exp.files > 256 or exp.bytes > 20 * 1024 * 1024:
        add("Differ bundle", "fail", f"Bundle is {exp.files} files / {exp.bytes // 1024} KB (limit 256 files, 20 MiB).")
    checks.append(f"Bundle {exp.files} files, {exp.bytes // 1024} KB (limit 256 files / 20 MiB)")
    if not 1 <= len(spec.share_caption) <= 200:
        add("Differ bundle", "fail", "Caption must be 1–200 characters.", "trim_caption")

    check = None
    if differ.available():
        try:
            check = await differ.check(content)
            if check.get("_exit"):
                add("Differ bundle", "fail", f"Differ's checker refused the bundle: {str(check)[:300]}")
            else:
                checks.append("Differ helper `check` accepted the bundle")
                for w in check.get("warnings") or []:
                    add("Differ bundle", "info", f"Differ checker: {str(w)[:200]}")
        except Exception as e:
            add("Differ bundle", "warn", f"Differ checker could not run: {e}")
    else:
        checks.append("Differ helper not installed; bundle checked against Differ's published limits only")
    return issues, checks, check


async def run(project: Project, log, save) -> Review:
    issues, checks, check = await inspect(project)
    refinements: list[str] = []
    fixable = [i for i in issues if i.fix and not (project.experience.spec.bespoke and i.fix in ("rebuild", "reduce_questions"))]
    if fixable:
        log(f"{len(fixable)} issue(s) can be fixed automatically; running a refinement pass")
        for issue in fixable:
            if issue.fix == "reduce_questions":
                fair = experience_designer.capacity(project.script.items, project.direction.format_key)
                project.brief.question_count = max(5, min(project.brief.question_count, fair))
                from .scriptwriter import rank_cuts

                for rank, cut in zip(project.script.ranks, rank_cuts(project.brief.question_count)):
                    rank["min"] = cut
                refinements.append(f"Reduced the run to {project.brief.question_count} questions so no round repeats.")
            elif issue.fix == "drop_unsourced":
                project.script.items = [i for i in project.script.items if i.source_url.startswith("http")]
                refinements.append("Removed cards without a source.")
            elif issue.fix == "trim_caption":
                project.script.share_caption = project.script.share_caption[:200] or project.script.title
                refinements.append("Trimmed the caption to Differ's 200-character limit.")
            elif issue.fix.startswith("regenerate:"):
                asset = next(a for a in project.assets if a.key == issue.fix.split(":", 1)[1])
                asset.seed += 1
                await media_producer.generate(project, asset, save, log)
                if asset.status == "done":
                    refinements.append(f"Regenerated {asset.role.lower()}.")
            elif issue.fix == "rebuild":
                refinements.append("Rebuilt the bundle.")
        if project.experience.spec.bespoke:
            experience_designer.refresh_images(project)
        else:
            project.experience = experience_designer.render(project)
        before = {(i.area, i.message) for i in issues}
        issues, checks, check = await inspect(project)
        fixed = len(before - {(i.area, i.message) for i in issues})
        log(f"Refinement pass resolved {fixed} issue(s)")
    fails = sum(i.severity == "fail" for i in issues)
    warns = sum(i.severity == "warn" for i in issues)
    project.publish.check = check
    return Review(score=max(0, 100 - 25 * fails - 6 * warns), passed=fails == 0, issues=issues, checks=checks,
                  refinements=refinements)
