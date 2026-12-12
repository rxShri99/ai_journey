from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ..demo_data import is_graveyard
from ..models import AssetRequirement, CreativeDirection, Project
from ..providers import llm
from .briefing import FAMILIES, NOT_A_GAME
from ..themes import (DISPLAY_FONTS, PALETTE_KEYS, THEME_FONT, THEMES, custom_palette_colors, palette_colors,
                      pick_theme, repair_palette, typography)

FORMAT_NAMES = {
    "duel": "Head to head (pick the bigger of two)",
    "lineup": "Line-up (put three in order)",
    "pricetag": "Price tag (pick the real figure)",
}


class _Palette(BaseModel):
    bg: str
    surface: str
    stone: str = Field(description="card colour, close to bg")
    ink: str
    muted: str
    accent: str
    accent2: str
    good: str
    bad: str


class _Concept(BaseModel):
    concept_name: str = Field(description="1-3 words, at most 22 characters, a title not a sentence")
    family: Literal["timeline", "toy", "story", "about-you", "maker", "card", "explorer", "relax", "music", "tool", "puzzle", "game", "quiz"]
    kind: str = Field(description="what this piece is, 2-5 words, e.g. 'a lantern you light', 'a letter you finish'")
    hook: str = Field(description="what a stranger understands within a second of seeing it, one short line")
    action: str = Field(description="the one gesture the visitor makes and what it does in this world")
    payoff: str = Field(description="what they come away with: something they made, found, felt or were told. Not a score unless it is a game")
    share_motive: str = Field(description="who they would send it to and why")
    data_need: Literal["numbers", "facts", "none"] = Field(description="numbers: ONLY if the piece ranks or compares real published figures; facts: it shows true stories or details; none: a toy, maker or game that states nothing about the real world")
    research_brief: str = Field(description="what the researcher should bring back, one sentence; empty if none")
    narrator_name: str = Field(default="", description="timeline only: the narrator character's name")
    narrator_role: str = Field(default="", description="timeline only: who they are in this world and why they are the one telling it, one sentence. An invented witness or guide, never a real named person")
    narrator_look: str = Field(default="", description="timeline only: what the character looks like for a portrait: age, clothes, one distinctive object, expression")
    tagline: str = Field(description="at most 8 words")
    summary: str = Field(description="2-3 sentences describing the world and what the visitor does")
    scene_subject: str = Field(description="one physical place or object every image depicts, no people")
    art_direction: str = Field(description="place, time of day, light, weather and materials, one sentence")
    colour_words: str = Field(description="the palette in plain colour names for an image model, and what to avoid")
    palette: _Palette
    colour_names: dict[str, str] = Field(description="an evocative 1-2 word name for each palette key")
    display_font: Literal["editorial-serif", "poster-condensed", "modern-wide"]
    format: Literal["duel", "lineup", "pricetag"]
    visual_language: list[str] = Field(min_length=4, max_length=4)
    story_structure: list[str] = Field(min_length=5, max_length=5)
    interaction_concept: str
    decisions: list[str] = Field(min_length=3, max_length=4, description="each a decision and the reason for it")


def _assets(style: str, subject: str, narrator: str = "") -> list[AssetRequirement]:
    def req(key, kind, role, aspect, what):
        return AssetRequirement(key=key, kind=kind, role=role, aspect=aspect, prompt=f"{what}. {style}")

    character = []
    if narrator:
        portrait = style.replace(", no people", "").replace("no people", "").replace("Layered silhouettes separated by haze, ", "")
        character = [AssetRequirement(
            key="narrator", kind="image", role="Narrator character", aspect="2:3",
            prompt=f"Character portrait, one person only, waist up, centred, looking at the viewer, plain uncluttered "
                   f"background: {narrator}. {portrait}")]
    return character + [
        req("hero", "image", "Hero image", "16:9", f"Wide establishing shot of {subject}"),
        req("background", "image", "Experience background", "2:3", f"Calm vertical backdrop of {subject}, empty lower half for interface"),
        req("ill_stone", "image", "Supporting illustration", "1:1", f"Close study of a single object from {subject}"),
        req("ill_row", "image", "Supporting illustration", "1:1", f"A receding row from {subject}"),
        req("ill_city", "image", "Supporting illustration", "1:1", f"{subject} seen from far away, small in its surroundings"),
        req("thumbnail", "image", "Video thumbnail", "16:9", f"Title card over {subject}"),
        req("social", "image", "Social card", "1:1", f"Square share card over {subject}"),
        req("promo", "video", "Promo video", "9:16", "Vertical 30–60 second documentary cut from the stills with narration and captions"),
    ]


def _preset(project: Project) -> CreativeDirection:
    brief, board = project.brief, project.moodboard
    theme = pick_theme(f"{brief.aesthetic} {brief.idea} {brief.tone}", brief.style)
    t = THEMES[theme]
    fmt = brief.format if brief.format != "auto" else "duel"
    style = f"{t['art']} {t['colour']} Layered silhouettes separated by haze, no text, no logos, no people."
    decisions = [
        f"Theme: {t['label']}, chosen from the brief's tone rather than offered as an option.",
        f"Format: {FORMAT_NAMES[fmt].lower()}. The number has to feel like a verdict, not a statistic.",
        "Typography carries the figures: display type for names, mono for money and dates.",
    ]
    if board and board.principles:
        decisions.append(f"From the references: {board.principles[0]}")
    return CreativeDirection(
        concept_name="Startup Graveyard",
        tagline="Which one burned more?",
        summary="A night walk through a cemetery of well-funded companies. Every headstone carries a name, two dates "
        "and a sum, and the visitor has to judge the money buried under each.",
        art_direction=t["art"], theme=theme, palette=palette_colors(theme), typography=typography(THEME_FONT[theme]),
        visual_language=[
            "Headstones as cards: engraved capitals, inset border, dates in mono",
            "One cold moon as the only light source; haze separates the layers",
            "Figures revealed like an inscription being uncovered, never as a chart",
            "Film grain and a heavy vignette on every image",
        ],
        story_structure=[
            "Cold open: the scale of the money",
            "Three burials: the famous, the fraudulent, the absurd",
            "The turn: you think you can tell which lost more?",
            "The game: a run of rounds, a streak, a verdict",
            "The epitaph: your rank, ready to send to a founder you know",
        ],
        interaction_concept="Headstones rise with their sums hidden. The visitor judges them, the inscriptions are "
        "uncovered, the source is cited, and the next plot rises on its own.",
        experience_format=FORMAT_NAMES[fmt], format_key=fmt, display_font=THEME_FONT[theme], style_prompt=style,
        asset_requirements=_assets(style, "a fog-bound graveyard of headstones at night under one cold moon"),
        decisions=decisions, mode="mock",
    )


async def run(project: Project, log) -> CreativeDirection:
    brief, board = project.brief, project.moodboard
    if not llm.available():
        if not is_graveyard(brief.idea):
            project.notices.append(
                "No language model is connected (FAL_KEY), so this brief runs on the curated Startup Graveyard concept."
            )
        return _preset(project)

    import re

    chosen = re.search(r"\[([a-z-]+)\]", brief.experience)
    family = chosen.group(1) if chosen and chosen.group(1) in FAMILIES else ""
    log("Deciding the concept, palette, type and what kind of piece it is")
    refs = "\n".join(f"- {r.title}: {r.takeaway or r.description} (palette {', '.join(r.palette[:4])})" for r in board.references) if board else ""
    preset = THEMES.get(brief.style)
    concept = await llm.complete_json(
        "You are a decisive creative director. You make specific, surprising choices rooted in the subject and you "
        "never fall back on a default look. You do not restate the brief.",
        f"Idea: {brief.idea}\n"
        f"Creator asked for this look: {brief.aesthetic or (preset['label'] + ': ' + preset['art'] if preset else 'your call')}\n"
        f"Narrator voice: {brief.voice or brief.tone or 'your call'}\n"
        f"Research angle: {brief.angle or 'your call'}\n"
        f"Audience: {brief.audience or 'general'}\n"
        f"What the creator wants it to be: {brief.experience or 'your call'}\n"
        + (f"Its family is fixed: {family} = {FAMILIES[family]}.\n" if family else
           "Choose its family yourself. Families: " + "; ".join(f"{k} ({v})" for k, v in FAMILIES.items()) + ". "
           "Most ideas are better as something other than a game or a quiz; choose those only if the idea is "
           "itself a contest.\n") +
        f"What the creator wants researched: {brief.angle or 'your call'}\n"
        f"Design references found for this look (extract principles, do not copy):\n{refs}\n\n"
        "Design one small interactive piece for a phone, the kind people open in a feed, spend a minute with "
        "and send to someone. It is built as a bespoke web page, so it can be anything: decide what it is (kind), "
        "the hook, the single gesture (action), what the visitor comes away with (payoff) and why someone shares "
        "it. The gesture must be how you do what the piece is about, never interaction for its own sake. Unless "
        "the family is game, puzzle or quiz, there is NO score, timer, lives, levels, streak, rank, or winning and "
        "losing anywhere in the concept, and you never call it a game or say 'play'.\n"
        "If the idea is about things that happened in order and the creator has not chosen otherwise, make it a "
        "timeline. A timeline needs a narrator character: invent one who belongs to this world and has a reason "
        "to be telling it (name, role, look), and set data_need to facts.\n"
        "Palette rules: nine #rrggbb colours. bg and stone are the page and the card; ink must be clearly readable "
        "on both; accent is the signature colour; good and bad mark right and wrong answers. Derive the colours "
        "from the look the creator asked for and the references, not from habit.\n"
        "display_font: editorial-serif (elegant, investigative), poster-condensed (tall capitals, loud), or "
        "modern-wide (heavy wide grotesque, contemporary).\n"
        "format: only matters as a fallback; pick duel.\n"
        "Every decision must name what in the creator's answers or the references caused it.",
        _Concept,
    )
    if concept is None:
        raise RuntimeError("The language model returned no usable creative direction")
    palette = repair_palette(concept.palette.model_dump())
    if palette is None:
        raise RuntimeError("The creative direction came back with an unusable palette")
    if palette != {k: v.lower() for k, v in concept.palette.model_dump().items()}:
        log("Adjusted the palette so text stays readable on the cards")
    fmt = brief.format if brief.format != "auto" else concept.format
    timeline = (family or concept.family) == "timeline"
    if timeline:
        concept.data_need = "facts"
        concept.narrator_name = concept.narrator_name or "The Keeper"
        concept.narrator_role = concept.narrator_role or "the one who was there and remembers it in order"
        concept.narrator_look = concept.narrator_look or "an older storyteller in period clothes holding a lantern, kind expression"
        if not concept.research_brief:
            concept.research_brief = "The key dated events of this story, in order."
    style = (f"{concept.art_direction} {concept.colour_words} Cinematic, atmospheric depth, film grain, "
             "no text, no letters, no logos, no people.")
    font = concept.display_font if concept.display_font in DISPLAY_FONTS else "editorial-serif"
    return CreativeDirection(
        concept_name=concept.concept_name.strip()[:28], tagline=concept.tagline, summary=concept.summary,
        art_direction=concept.art_direction, theme="custom",
        palette=custom_palette_colors(palette, {k: concept.colour_names.get(k, "") for k in PALETTE_KEYS}),
        typography=typography(font), visual_language=concept.visual_language, story_structure=concept.story_structure,
        interaction_concept=concept.interaction_concept, experience_format=concept.kind, format_key=fmt,
        display_font=font, style_prompt=style,
        asset_requirements=_assets(style, concept.scene_subject, concept.narrator_look if timeline else ""),
        narrator_name=concept.narrator_name if timeline else "", narrator_role=concept.narrator_role if timeline else "",
        narrator_look=concept.narrator_look if timeline else "",
        decisions=concept.decisions, mode="live", bespoke=True, family=family or concept.family, kind=concept.kind, hook=concept.hook,
        action=concept.action, payoff=concept.payoff, share_motive=concept.share_motive,
        data_need=concept.data_need, research_brief=concept.research_brief,
    )
