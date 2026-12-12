"""The agents interview the creator before anything is made. Each question comes from the agent that needs the answer."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..demo_data import is_graveyard
from ..models import Briefing, BriefingOption, BriefingQuestion
from ..providers import llm

FORMATS = {
    "duel": ("Head to head", "Two cards, one question: which is bigger?"),
    "lineup": ("Line-up", "Three cards to put in order, biggest first."),
    "pricetag": ("Price tag", "One card, four figures: which one is real?"),
}
FAMILIES = {
    "timeline": "a true story told in order by a narrator character who is on screen throughout; at each moment the visitor does one small thing to move the story on",
    "toy": "a plaything with no score, timer or ending: poke it, drag it, light it, and it responds",
    "story": "a short story the visitor steers with choices, with more than one ending",
    "about-you": "the visitor answers a few things about themselves and gets a personal result to keep or send",
    "maker": "the visitor makes something of their own (a drawing, a card, a mix, a name) and keeps or sends it",
    "card": "a message or gift made for one particular person to open",
    "explorer": "something to wander through at the visitor's own pace: a map, a timeline, a cabinet of objects",
    "relax": "a calm, slow piece with no goal",
    "music": "an instrument or sound toy",
    "tool": "something small and useful",
    "puzzle": "one thing to work out, with a satisfying solve",
    "game": "a challenge with a score, a timer or a win and lose state",
    "quiz": "questions with right and wrong answers",
}
NOT_A_GAME = {"timeline", "toy", "story", "about-you", "maker", "card", "explorer", "relax", "music", "tool"}


AGENTS = {
    "aesthetic": ("Creative Director", "VASA · fal"),
    "format": ("Experience Designer", "Differ"),
    "experience": ("Experience Designer", "Differ"),
    "angle": ("Researcher", "Firecrawl"),
    "voice": ("Scriptwriter", "VYBE"),
}


class _Opt(BaseModel):
    name: str = Field(description="2-4 words")
    hint: str = Field(description="at most 14 words")


class _Q(BaseModel):
    question: str = Field(description="at most 24 words, in that agent's own voice, specific to this idea")
    options: list[_Opt] = Field(min_length=3, max_length=3)


class _Plan(BaseModel):
    aesthetic: _Q
    format: _Q
    angle: _Q
    voice: _Q


class _Kind(BaseModel):
    family: str = Field(description="one of: " + ", ".join(FAMILIES))
    name: str = Field(description="2-4 words")
    hint: str = Field(description="what the visitor does and what they get, at most 16 words")


class _LivePlan(BaseModel):
    aesthetic: _Q
    experience_question: str = Field(description="at most 20 words, plain and concrete")
    experiences: list[_Kind] = Field(min_length=3, max_length=3)
    angle: _Q
    voice: _Q


def _static(idea: str) -> _Plan:
    grave = is_graveyard(idea)
    return _Plan(
        aesthetic=_Q(question="Before I brief the image team: what world should this live in?", options=[
            _Opt(name="Noir editorial", hint="Night, one cold light, violet haze, serif headlines"),
            _Opt(name="Neon arcade", hint="Magenta and cyan on black, cabinet glow, poster capitals"),
            _Opt(name="Paper archive", hint="Cream newsprint, oxblood stamps, halftone grain"),
        ]),
        format=_Q(question="How should people play it?", options=[_Opt(name=n, hint=h) for n, h in FORMATS.values()]),
        angle=_Q(question="Which number should I chase down?" if not grave else "Which story should the numbers tell?", options=[
            _Opt(name="The biggest sums", hint="Rank everything by the headline figure"),
            _Opt(name="The fastest falls", hint="Favour the ones that collapsed quickest"),
            _Opt(name="The famous names", hint="Stick to the ones people will recognise"),
        ]),
        voice=_Q(question="And how should it talk to people?", options=[
            _Opt(name="Deadpan obituary", hint="Dry, short, a little cruel"),
            _Opt(name="Investigative", hint="Measured, precise, lets the figures land"),
            _Opt(name="Game-show host", hint="Fast, teasing, keeps score out loud"),
        ]),
    )


class _Intent(BaseModel):
    intent: str = Field(description="'change' or 'new'")


async def classify(message: str, title: str) -> str:
    import re

    if llm.available():
        got = await llm.complete_json(
            "You route messages in a creative studio chat.",
            f"The creator just received an interactive piece called “{title}”. Their next message is:\n“{message}”\n"
            "Answer 'change' if they want that piece altered in any way (look, behaviour, content, difficulty, wording), "
            "or 'new' if they are describing a different piece to make.",
            _Intent,
        )
        if got and got.intent in ("change", "new"):
            return got.intent
    return "change" if re.match(r"\s*(make|change|add|remove|more|less|turn|fix|use|swap|replace|can you|could you|i want it|it should)\b", message, re.I) else "new"


async def run(idea: str) -> Briefing:
    if llm.available():
        plan = await llm.complete_json(
            "You are four members of a creative studio interviewing a creator before production. Each asks exactly "
            "one short, concrete question that could only be asked about THIS idea. No jargon, no rhetorical "
            "flourishes, nothing a different idea could be asked.",
            f"The creator's idea: {idea}\n\n"
            "aesthetic — the Creative Director asks which visual world this should live in and offers three sharply "
            "different art directions invented for this subject. Each option: a 2-4 word name and a hint naming a "
            "real place, its light and its two or three colours.\n"
            "experiences — the Experience Designer asks what kind of thing this should be and proposes three "
            "interactive pieces from three DIFFERENT families. Families: "
            + "; ".join(f"{k} ({v})" for k, v in FAMILIES.items()) + ". "
            "If the idea is about things that happened in order (a history, a life, a journey, a rise and fall, "
            "how something came to be), the FIRST proposal must be a timeline and its hint must name the "
            "character who narrates it: an invented witness or guide who belongs to that world (a flight "
            "controller, a lighthouse keeper, a museum cat), never a real named person. "
            "Most pieces people love are not games. At most ONE of the three may be a game, puzzle or quiz, and it "
            "must not be listed first; the other two must have no score, timer, levels or right answers. Each must "
            "be something only this subject could produce, and work on a phone with taps, drags or holds.\n"
            "angle — the Researcher asks what real material to bring back and offers three specific kinds of "
            "facts, numbers, quotes or stories that are published about this subject.\n"
            "voice — the Scriptwriter asks how it should sound and offers three distinct narrator voices suited to "
            "this subject.",
            _LivePlan,
        )
        if plan:
            def opts(q: _Q) -> list[BriefingOption]:
                return [BriefingOption(label=o.name, value=f"{o.name}: {o.hint}", hint=o.hint) for o in q.options]

            kinds = [BriefingOption(label=k.name, value=f"{k.name} [{k.family.strip().lower()}]: {k.hint}",
                                    hint=f"{k.family.strip().capitalize()}. {k.hint}") for k in plan.experiences]
            rows = [("aesthetic", plan.aesthetic.question, opts(plan.aesthetic)),
                    ("experience", plan.experience_question, kinds),
                    ("angle", plan.angle.question, opts(plan.angle)),
                    ("voice", plan.voice.question, opts(plan.voice))]
            return Briefing(idea=idea, mode="live", questions=[
                BriefingQuestion(id=f, field=f, agent=AGENTS[f][0], tool=AGENTS[f][1], question=q, options=o) for f, q, o in rows
            ])
    plan = _static(idea)
    questions = []
    for field in ("aesthetic", "format", "angle", "voice"):
        q: _Q = getattr(plan, field)
        agent, tool = AGENTS[field]
        if field == "format":
            options = [BriefingOption(label=name, value=k, hint=hint) for k, (name, hint) in FORMATS.items()]
        else:
            options = [BriefingOption(label=o.name, value=f"{o.name}: {o.hint}", hint=o.hint) for o in q.options]
        questions.append(BriefingQuestion(id=field, field=field, agent=agent, tool=tool, question=q.question, options=options))
    return Briefing(idea=idea, questions=questions, mode="mock")
