from __future__ import annotations

import re

from pydantic import BaseModel, Field

from ..demo_data import GRAVEYARD_RANKS, GRAVEYARD_SCENES
from ..models import Item, Project, Scene, Script
from ..providers import llm

SCENE_KEYS = ["hero", "ill_stone", "ill_row", "ill_city", "background", "thumbnail"]
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")

GRAVE_LABELS = {
    "kicker": "An interactive documentary", "lies": "Here lies", "sum": "Raised", "begin": "Enter",
    "right": "Correct.", "wrong": "Buried.", "finish": "Read your epitaph", "share": "Send this to a founder",
    "q_duel": "Which one raised more?", "q_lineup": "Rank them. Most raised first.", "q_pricetag": "How much did it raise?",
}
PLAIN_LABELS = {
    "kicker": "An interactive story", "lies": "Contender", "sum": "Figure", "begin": "Start",
    "right": "Correct.", "wrong": "Not quite.", "finish": "See your result", "share": "Share your result",
}


class _Scene(BaseModel):
    on_screen: str = Field(description="the caption burned into the video, at most 7 words; words the viewer reads, not a description of the picture")
    narration: str = Field(description="one sentence, at most 24 words")


class _Rank(BaseModel):
    title: str = Field(description="1-3 words")
    line: str = Field(description="at most 10 words")


class _Copy(BaseModel):
    hook: str = Field(description="at most 14 words, the dare that opens the game")
    kicker: str = Field(description="2-4 words above the title")
    card_label: str = Field(description="1-2 words printed at the top of every card, e.g. 'Here lies'")
    value_label: str = Field(description="one word above the hidden figure, e.g. 'Raised'")
    begin: str = Field(description="one word on the start button")
    right: str = Field(description="one word shown for a correct answer")
    wrong: str = Field(description="one word shown for a wrong answer")
    q_duel: str = Field(description="at most 7 words: asked when two cards are shown")
    q_lineup: str = Field(description="at most 8 words: asked when three cards must be ordered, biggest first")
    q_pricetag: str = Field(description="at most 7 words: asked when one card is shown with four figures")
    finish: str = Field(description="2-4 words on the button that leads to the result")
    share: str = Field(description="3-6 words on the share button, naming who to send it to")
    scenes: list[_Scene] = Field(min_length=6, max_length=6)
    ranks: list[_Rank] = Field(min_length=4, max_length=4, description="worst to best")
    share_caption: str = Field(description="at most 140 characters, first person, no hashtags")


class _Promo(BaseModel):
    hook: str = Field(description="at most 12 words: the line that opens the piece")
    scenes: list[_Scene] = Field(min_length=6, max_length=6)
    share_caption: str = Field(description="at most 140 characters, first person, no hashtags")


async def _bespoke(project: Project, items: list[Item], log) -> Script:
    d, brief, r = project.direction, project.brief, project.research
    facts = [f for f in r.facts if f.confidence != "uncertain"]
    listing = "\n".join(f"- {f.subject}: {f.claim}" for f in facts) or "(none: make no factual claims at all)"
    known = " ".join(f"{f.claim} {f.display}" for f in facts).replace(",", "")
    prompt = (
        f"The piece: {d.concept_name}, {d.kind}. {d.summary}\nHook: {d.hook}\nWhat the visitor does: {d.action}\n"
        f"What they get: {d.payoff}\nWorld: {d.art_direction}\nNarrator voice: {brief.voice or brief.tone or 'your call'}\n"
        f"Facts (the only real-world claims you may make, figures exactly as given):\n{listing}\n\n"
        "Write the opening line of the piece, a first-person share caption, and a 30-second vertical promo in six "
        "scenes: a cold open, three beats that show what the piece is and what you do in it, an invitation to the "
        "viewer, and a closing title card. Sound like this narrator."
        + ("" if d.family in ("game", "puzzle", "quiz") else " This is not a game: no scores, challenges, dares or winning.")
    )
    promo = None
    for _ in range(2):
        promo = await llm.complete_json("You are a scriptwriter with a strong, specific voice. You never write filler.", prompt, _Promo)
        said = " ".join([promo.hook, promo.share_caption, *(s.on_screen + " " + s.narration for s in promo.scenes)]) if promo else ""
        if promo and all(n.replace(",", "") in known for n in NUMBER.findall(said) if len(n) > 1):
            break
        log("Script draft was unusable or used a figure that is not in the research; rewriting")
        promo = None
    if promo:
        scenes = [Scene(on_screen=s.on_screen, narration=s.narration, asset_key=k) for s, k in zip(promo.scenes, SCENE_KEYS)]
        hook, caption = promo.hook, promo.share_caption
    else:
        lines = [(d.tagline, d.hook), (d.kind, d.summary.split(". ")[0] + "."), (d.concept_name, d.action),
                 (d.tagline, d.payoff), ("Your turn", d.share_motive), (d.concept_name, f"{d.concept_name}. Open it now.")]
        scenes = [Scene(on_screen=o[:60], narration=n, asset_key=k) for (o, n), k in zip(lines, SCENE_KEYS)]
        hook, caption = d.hook, f"{d.concept_name}. {d.tagline}"
    log(f"Wrote the opening line, the share caption and {len(scenes)} promo scenes")
    return Script(title=d.concept_name, hook=hook, question=d.tagline, outline=d.story_structure, scenes=scenes,
                  captions=[s.on_screen for s in scenes], items=items, ranks=[], share_caption=caption[:200],
                  labels={}, mode="live" if promo else "mock")


def _items(project: Project) -> list[Item]:
    items = []
    for f in project.research.facts:
        if f.value is None or f.confidence == "uncertain":
            continue
        items.append(
            Item(id=f.meta.get("id") or f.subject.lower(), name=f.subject, value=f.value, display=f.display,
                 years=f.meta.get("years", ""), epitaph=f.meta.get("epitaph", ""), explanation=f.claim,
                 source_url=f.source_url, source_title=f.source_title)
        )
    return sorted(items, key=lambda i: -i.value)


def rank_cuts(n: int) -> list[int]:
    return [0, round(n * 0.4), round(n * 0.7), n]


def _grounded(copy: _Copy, items: list[Item]) -> bool:
    """Every figure the copy mentions must already be in the research."""
    known = " ".join(f"{i.display} {i.explanation} {i.years}" for i in items).replace(",", "")
    said = " ".join([copy.hook, copy.share_caption, *(s.on_screen + " " + s.narration for s in copy.scenes)])
    return all(n.replace(",", "") in known for n in NUMBER.findall(said))


async def _write(project: Project, items: list[Item], log) -> _Copy | None:
    d, brief, r = project.direction, project.brief, project.research
    facts = "\n".join(f"- {i.name} ({i.years}): {i.display}. {i.explanation}" for i in items)
    prompt = (
        f"Concept: {d.concept_name}. {d.summary}\nWorld: {d.art_direction}\n"
        f"Narrator voice: {brief.voice or brief.tone or 'dry and precise'}\n"
        f"What the figures measure: {r.metric}\nFacts (the only figures you may use, written exactly as given):\n{facts}\n\n"
        "Write the copy for a mobile card game and its 30-second promo. Everything must sound like this narrator and "
        "belong to this world; the labels should be words from that world, not generic interface words. Six promo "
        "scenes: a cold open, three that each feature one item and its figure, a turn that dares the viewer, and a "
        "closing title card. Four result ranks from worst to best. Mention no figure that is not in the facts."
    )
    for attempt in range(2):
        copy = await llm.complete_json("You are a scriptwriter with a strong, specific voice. You never write filler.", prompt, _Copy)
        if copy and _grounded(copy, items):
            return copy
        log("Script draft used a figure that is not in the research; rewriting" if copy else "Script draft was unusable; rewriting")
    return None


async def run(project: Project, log) -> Script:
    d, brief, r = project.direction, project.brief, project.research
    items = _items(project)
    if d.bespoke and llm.available():
        return await _bespoke(project, items, log)
    cuts = rank_cuts(brief.question_count)
    curated = "curated" in r.provider.lower()
    question = r.question or d.tagline

    copy = await _write(project, items, log) if llm.available() and d.mode == "live" else None
    if copy:
        labels = {
            "kicker": copy.kicker, "lies": copy.card_label, "sum": copy.value_label, "begin": copy.begin,
            "right": copy.right.rstrip(".") + ".", "wrong": copy.wrong.rstrip(".") + ".", "finish": copy.finish,
            "share": copy.share, "q_duel": copy.q_duel, "q_lineup": copy.q_lineup, "q_pricetag": copy.q_pricetag,
        }
        scenes = [Scene(on_screen=s.on_screen, narration=s.narration, asset_key=k) for s, k in zip(copy.scenes, SCENE_KEYS)]
        ranks = [{"min": c, "title": k.title, "line": k.line} for c, k in zip(cuts, copy.ranks)]
        hook, caption, mode = copy.hook, copy.share_caption, "live"
    elif curated:
        labels = dict(GRAVE_LABELS)
        scenes = [Scene(on_screen=o if k != "thumbnail" else d.concept_name, asset_key=k, narration=n) for o, k, n in GRAVEYARD_SCENES]
        ranks = [{**rank, "min": c} for rank, c in zip(GRAVEYARD_RANKS, cuts)]
        hook, mode = "Dead startups. Buried money. Judge them.", "mock"
        caption = "Two dead startups, one burned more money. Can you tell which?"
    else:
        labels = {**PLAIN_LABELS, "q_duel": question, "q_lineup": f"Rank by {r.metric}. Highest first.",
                  "q_pricetag": f"What was its {r.metric}?"}
        lines = [(d.tagline, d.summary.split(". ")[0] + ".")]
        lines += [(f"{i.name}: {i.display}", i.explanation) for i in items[:3]]
        lines += [(question, f"{len(items)} contenders. {question}"), (d.concept_name, f"{d.concept_name}. Play it now.")]
        scenes = [Scene(on_screen=o, narration=n, asset_key=k) for (o, n), k in zip(lines, SCENE_KEYS)]
        names = [("Tourist", "A coin would have done as well."), ("Regular", "You have a feel for it."),
                 ("Expert", "You know this ground."), ("Oracle", "A perfect run.")]
        ranks = [{"min": c, "title": t, "line": line} for c, (t, line) in zip(cuts, names)]
        hook, caption, mode = f"{len(items)} contenders. {question}", f"{d.concept_name}. {question}", "mock"

    labels["question"] = labels.get(f"q_{d.format_key}") or question
    log(f"Wrote {len(scenes)} scenes and {len(items)} playable cards")
    return Script(
        title=d.concept_name, hook=hook, question=labels["question"], outline=d.story_structure, scenes=scenes,
        captions=[s.on_screen for s in scenes], items=items, ranks=ranks, share_caption=caption[:200],
        labels=labels, mode=mode,
    )
