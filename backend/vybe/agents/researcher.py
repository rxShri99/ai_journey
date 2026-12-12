from __future__ import annotations

import asyncio
import re

from pydantic import BaseModel

from ..demo_data import GRAVEYARD_CONFLICTS, GRAVEYARD_ITEMS, GRAVEYARD_UNCERTAIN, is_graveyard
from ..models import Fact, Project, Research, SourceDoc
from ..providers import firecrawl, llm

MONEY = re.compile(r"\$\s?([\d,.]+)\s?(billion|million|bn|b|m)\b", re.I)


def _millions(text: str) -> list[float]:
    out = []
    for num, unit in MONEY.findall(text):
        try:
            v = float(num.replace(",", "").rstrip("."))
        except ValueError:
            continue
        out.append(v * 1000 if unit.lower() in ("billion", "bn", "b") else v)
    return out


def _curated() -> tuple[list[Fact], list[SourceDoc]]:
    facts = [
        Fact(subject=i["name"], claim=i["basis"], value=i["value"], unit="US$ millions", display=i["display"],
             source_url=i["url"], source_title=f"{i['name']} – Wikipedia", confidence=i["confidence"],
             meta={"id": i["id"], "years": i["years"], "epitaph": i["epitaph"]})
        for i in GRAVEYARD_ITEMS
    ]
    facts += [
        Fact(subject=u["name"], claim=u["claim"], source_url=u["url"], source_title=f"{u['name']} – Wikipedia",
             confidence="uncertain", note="Excluded from the game.")
        for u in GRAVEYARD_UNCERTAIN
    ]
    return facts, [SourceDoc(url=f.source_url, title=f.source_title, snippet=f.claim) for f in facts]


async def _corroborate(facts: list[Fact], log) -> tuple[list[SourceDoc], list[str], int]:
    """Second-source check through Firecrawl search: does an independent result state a matching figure?"""
    targets = [f for f in facts if f.value][:6]
    sem = asyncio.Semaphore(2)
    extra, conflicts, agreed = [], [], 0

    async def one(f: Fact):
        nonlocal agreed
        async with sem:
            try:
                docs = await firecrawl.search(f"{f.subject} startup total funding raised", limit=3)
            except Exception as e:
                log(f"Firecrawl: {f.subject} lookup failed ({str(e)[:80]})")
                return
        key = f.subject.split(".")[0].lower()
        docs = [d for d in docs if "wikipedia.org" not in d.url and key in f"{d.title} {d.snippet}".lower()]
        seen = [v for d in docs for v in _millions(f"{d.title} {d.snippet}")]
        extra.extend(docs[:2])
        if any(abs(v - f.value) / f.value <= 0.12 for v in seen):
            agreed += 1
            f.note = (f.note + " Corroborated by a second source via Firecrawl.").strip()
            log(f"Firecrawl: {f.subject} {f.display} matches a second source")
        elif seen:
            near = min(seen, key=lambda v: abs(v - f.value))
            conflicts.append(
                f"{f.subject}: no search snippet restates the {f.display} total (nearest figure ${near:,.0f}M, "
                "likely a single round). Left as stated by the primary source."
            )
            log(f"Firecrawl: {f.subject} not restated by a second source")

    await asyncio.gather(*(one(f) for f in targets))
    return extra, conflicts, agreed


NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _dense(text: str, budget: int = 8000) -> str:
    """The figure-bearing lines of a page (table rows, list items), within a character budget."""
    lines = [re.sub(r"\]\([^)]*\)", "]", ln).strip() for ln in text.splitlines()]
    keep = [ln[:500] for ln in lines if len(NUMBER.findall(ln)) >= 2 or re.search(r"\$\s?\d|\d{3}", ln)]
    out, used = [], 0
    for ln in keep or lines:
        if used + len(ln) > budget:
            break
        out.append(ln)
        used += len(ln) + 1
    return "\n".join(out)


def _stated(display: str, text: str) -> bool:
    nums = [n.replace(",", "") for n in NUMBER.findall(display)]
    flat = text.replace(",", "")
    return bool(nums) and all(n in flat for n in nums)


class _Plan(BaseModel):
    question: str
    metric: str
    unit_label: str
    queries: list[str]


class _Found(BaseModel):
    name: str
    value: float
    display: str
    years: str = ""
    epitaph: str
    basis: str
    source_url: str


class _Extraction(BaseModel):
    items: list[_Found]
    conflicts: list[str] = []


async def _open_topic(project: Project, log, angle: str = "") -> Research | None:
    """Any topic: plan a comparable metric, search and scrape with Firecrawl, extract only what the pages state."""
    idea = project.brief.idea
    plan = await llm.complete_json(
        "You plan research for a comparison game.",
        f"Brief: {idea}\nAngle the creator chose: {angle or 'your call: pick the metric with the most published figures'}\n"
        "Choose ONE numeric metric that lets items be compared, following the chosen angle where it has published "
        "numbers. Give the question a player is asked when shown two items (e.g. 'Which lost more money?'), `metric` "
        "as a short noun phrase (e.g. 'money lost'), a short unit label, and 3 web search queries that will surface "
        "list-style pages with that number for many items.",
        _Plan,
    )
    if not plan:
        return None
    docs: list[SourceDoc] = []
    for q in plan.queries[:3]:
        log(f"Firecrawl search: {q}")
        try:
            docs += await firecrawl.search(q, limit=4, markdown=True)
        except Exception as e:
            log(f"Firecrawl search failed: {str(e)[:100]}")
    docs = list({d.url: d for d in docs}.values())
    docs.sort(key=lambda d: -len(_dense(d.snippet)))
    docs = [d for d in docs if len(_dense(d.snippet)) > 300][:6]
    if not docs:
        return None
    corpus = "\n\n".join(f"SOURCE {d.url}\n{_dense(d.snippet)}" for d in docs)
    found = await llm.complete_json(
        "You extract facts. Use only what the sources state. Never invent a number or a URL.",
        f"Question: {plan.question}\nFrom the sources below extract 10-16 distinct items with the numeric value for the "
        f"metric ({plan.unit_label}; every value in that same unit), a short display string using the figure exactly "
        "as the source prints it, years if stated, a "
        "dry, specific one-line epitaph of at most 6 words, `basis` as one plain sentence a player can read that states "
        "the figure and what it measures (never a raw table row), and the source_url it came from. The display "
        "string must include the unit, e.g. '$172 million'. Skip any item whose figure is given as a range. Prefer the "
        "most complete source and add items from the others only where they use the same unit and definition; "
        f"never convert units yourself. List disagreements between sources in conflicts.\n\n{corpus}",
        _Extraction,
    )
    if not found:
        return None
    by_url = {d.url: d for d in docs}
    facts = []
    for it in found.items:
        doc = by_url.get(it.source_url)
        if not doc or it.value <= 0:
            continue
        stated = _stated(it.display, doc.snippet)
        facts.append(
            Fact(subject=it.name, claim=it.basis, value=it.value, unit=plan.unit_label, display=it.display,
                 source_url=it.source_url, source_title=doc.title, confidence="reported" if stated else "uncertain",
                 note="" if stated else "Figure not found verbatim in the source; excluded from the game.",
                 meta={"id": re.sub(r"[^a-z0-9]+", "-", it.name.lower()).strip("-"), "years": it.years, "epitaph": it.epitaph})
        )
    seen: set[str] = set()
    facts = [f for f in facts if not (f.meta["id"] in seen or seen.add(f.meta["id"]))]
    if sum(f.confidence != "uncertain" for f in facts) < 6:
        log("Too few figures could be traced to a source")
        return None
    return Research(
        topic=idea, queries=plan.queries, sources=[SourceDoc(url=d.url, title=d.title, snippet=d.snippet[:300]) for d in docs],
        facts=facts, conflicts=found.conflicts,
        assumptions=[f"Player question: {plan.question}", "Figures are as stated by each source and are not independently audited."],
        provider="Firecrawl search + scrape", mode="live", metric=plan.metric, question=plan.question,
    )


class _NotesPlan(BaseModel):
    queries: list[str]


class _Note(BaseModel):
    subject: str
    claim: str
    source_url: str
    when: str = ""


class _Notes(BaseModel):
    notes: list[_Note]
    conflicts: list[str] = []


async def _open_notes(project: Project, log) -> Research | None:
    """Source material for pieces that need true details rather than a ranked metric."""
    d, brief = project.direction, project.brief
    plan = await llm.complete_json(
        "You plan web research for an interactive piece.",
        f"Idea: {brief.idea}\nThe piece: {d.kind}. {d.summary}\nWhat to bring back: {d.research_brief or brief.angle}\n"
        + ("It is a timeline, so find overview pages that tell the whole story with its key dates in order, "
           "from its origins to its outcome, not raw logs or transcripts.\n" if d.family == "timeline" else "") +
        "Give 3 web search queries that will find pages with specific, checkable details for this.",
        _NotesPlan,
    )
    if not plan:
        return None
    docs: list[SourceDoc] = []
    for q in plan.queries[:3]:
        log(f"Firecrawl search: {q}")
        try:
            docs += await firecrawl.search(q, limit=3, markdown=True)
        except Exception as e:
            log(f"Firecrawl search failed: {str(e)[:100]}")
    docs = [d_ for d_ in {x.url: x for x in docs}.values() if len(d_.snippet) > 400][:6]
    if not docs:
        return None
    corpus = "\n\n".join(f"SOURCE {x.url}\n{re.sub(r'\]\([^)]*\)', ']', x.snippet)[:5000]}" for x in docs)
    found = await llm.complete_json(
        "You extract facts. Use only what the sources state. Never invent a detail, a number or a URL.",
        f"The piece being made: {d.kind}. {d.summary}\nWanted: {d.research_brief or brief.angle}\n"
        "From the sources below extract 8-14 distinct, specific details the piece can be built from. Each: the "
        "subject (a name), one plain sentence stating the detail, and the source_url it came from. "
        + ("This is a timeline: every item is one dated event, `when` is its date or year exactly as the source "
           "gives it, and the list is in chronological order. Choose the 8-10 turning points that carry the WHOLE "
           "story from how it began to how it ended, spread across its full span, each one something a newcomer "
           "would want to be told; never a run of routine entries from one stretch of it. "
           if d.family == "timeline" else "") + "List any "
        f"disagreements between sources in conflicts.\n\n{corpus}",
        _Notes,
    )
    if not found:
        return None
    by_url = {x.url: x for x in docs}
    facts = []
    for n in found.notes:
        doc = by_url.get(n.source_url)
        if not doc:
            continue
        nums = NUMBER.findall(n.claim)
        ok = _stated(n.claim, doc.snippet) if nums else True
        facts.append(Fact(subject=n.subject, claim=n.claim, source_url=n.source_url, source_title=doc.title,
                          confidence="reported" if ok else "uncertain", display=n.when, meta={"when": n.when},
                          note="" if ok else "A figure in this claim was not found in the source; left out."))
    if sum(f.confidence != "uncertain" for f in facts) < 5:
        return None
    return Research(
        topic=brief.idea, queries=plan.queries, sources=[SourceDoc(url=x.url, title=x.title, snippet=x.snippet[:300]) for x in docs],
        facts=facts, conflicts=found.conflicts,
        assumptions=["Details are as stated by each source and are not independently audited."],
        provider="Firecrawl search + scrape", mode="live", metric="", question="",
    )


async def run(project: Project, log) -> Research:
    idea = project.brief.idea
    d = project.direction
    if d and d.bespoke and d.data_need == "none":
        log("Nothing in this piece depends on real-world facts")
        return Research(topic=idea, queries=[], sources=[], facts=[], provider="Not needed for this piece", mode="live",
                        assumptions=["The piece makes no factual claims, so nothing was researched."])
    if d and d.bespoke and not is_graveyard(idea):
        if not firecrawl.live():
            return Research(topic=idea, queries=[], sources=[], facts=[], provider="Firecrawl unavailable", mode="mock",
                            assumptions=["No research was possible, so the piece makes no factual claims."])
        found = None
        if d.data_need == "numbers":
            found = await _open_topic(project, log, project.brief.angle) or await _open_topic(project, log)
        found = found or await _open_notes(project, log)
        if found:
            return found
        project.notices.append("The Researcher found nothing that could be traced to a source, so the piece makes no factual claims.")
        return Research(topic=idea, queries=[], sources=[], facts=[], provider="Firecrawl (nothing traceable found)", mode="live",
                        assumptions=["Nothing could be traced to a source, so the piece makes no factual claims."])
    live_direction = bool(project.direction and project.direction.mode == "live")
    custom_angle = bool(project.brief.angle) and not re.search(r"rais|fund|burn|sum|biggest|famous|fastest", project.brief.angle, re.I)
    if live_direction and firecrawl.live() and (not is_graveyard(idea) or custom_angle):
        angle = project.brief.angle
        research = await _open_topic(project, log, angle)
        if research is None and angle:
            log("No published figures for that angle; choosing the best-documented metric instead")
            research = await _open_topic(project, log)
            if research:
                project.notices.append(
                    f"The Researcher found no published figures for “{angle.split(':')[0]}” and used {research.metric} instead."
                )
        if research:
            return research
        if not is_graveyard(idea):
            raise RuntimeError(
                "Firecrawl did not return enough figures that could be traced to a source for this topic. "
                "Retry, or rephrase the idea around something with published numbers."
            )
        project.notices.append(
            f"Not enough sourced figures were found for the angle “{project.brief.angle.split(':')[0]}”, "
            "so the game uses verified funding totals instead."
        )

    facts, sources = _curated()
    log(f"Loaded {len(facts)} sourced facts on failed startups")
    conflicts = list(GRAVEYARD_CONFLICTS)
    provider, mode, queries = "Curated dataset (Wikipedia, read 2026-12-12)", "mock", []
    if firecrawl.live():
        log("Cross-checking the largest figures with Firecrawl search")
        extra, found, agreed = await _corroborate(facts, log)
        if extra:
            seen = {s.url for s in sources}
            sources += [d.model_copy(update={"snippet": d.snippet[:300]}) for d in extra if d.url not in seen]
            conflicts += found
            queries = [f"{f.subject} startup total funding raised" for f in facts[:6]]
            provider, mode = f"Firecrawl search ({agreed} of 6 figures corroborated) + curated dataset", "live"
        else:
            log("Firecrawl returned nothing; continuing on the curated dataset")
    return Research(
        topic="Venture-backed startups that shut down, ranked by money raised",
        queries=queries, sources=sources, facts=facts, conflicts=conflicts,
        assumptions=[
            "'Raised' means the figure each source states; definitions differ and each headstone says what its number covers.",
            "Lower-bound figures ('more than') are treated as the stated minimum.",
        ],
        provider=provider, mode=mode, metric="money raised", question="Which one raised more?",
    )
