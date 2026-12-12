"""Curated, deterministic data for demo mode and provider fallbacks.

Every funding figure below was read from the cited Wikipedia article on 2026-12-12.
Values are US$ millions. `basis` says exactly what the figure covers, because
"funding raised" is defined differently from company to company.
"""
from __future__ import annotations

from .models import Reference

W = "https://en.wikipedia.org/wiki/"

GRAVEYARD_ITEMS: list[dict] = [
    dict(id="katerra", name="Katerra", value=2000, display="$2B+", years="2015 – 2021",
         epitaph="Prefab promises, real debts.",
         basis="SoftBank's Vision Fund alone had reportedly invested more than $2 billion, including a December 2020 bailout.",
         confidence="reported", url=W + "Katerra"),
    dict(id="quibi", name="Quibi", value=1750, display="$1.75B", years="2018 – 2020",
         epitaph="Ten-minute shows. Eight-month run.",
         basis="Raised $1.75 billion from investors, then shut down eight months after launching.",
         confidence="verified", url=W + "Quibi"),
    dict(id="better-place", name="Better Place", value=850, display="~$850M", years="2007 – 2013",
         epitaph="Swappable batteries, no takers.",
         basis="Spent about $850 million in private capital before filing for bankruptcy in May 2013.",
         confidence="verified", url=W + "Better_Place_(company)"),
    dict(id="webvan", name="Webvan", value=771, display="$771M+", years="1996 – 2001",
         epitaph="Right idea, twenty years early.",
         basis="More than $396 million from venture capitalists plus $375 million raised at its 1999 IPO.",
         confidence="verified", url=W + "Webvan"),
    dict(id="theranos", name="Theranos", value=700, display="$700M+", years="2003 – 2018",
         epitaph="One drop of blood. No working test.",
         basis="Raised more than $700 million from venture capitalists and private investors.",
         confidence="verified", url=W + "Theranos"),
    dict(id="hyperloop-one", name="Hyperloop One", value=485, display="$485M+", years="2014 – 2023",
         epitaph="The tube never left the desert.",
         basis="Had raised over $485 million as of May 2019.",
         confidence="verified", url=W + "Hyperloop_One"),
    dict(id="zume", name="Zume", value=429, display="$429M+", years="2015 – 2023",
         epitaph="Robot pizza, then boxes, then nothing.",
         basis="Three disclosed rounds: $6 million, $48 million and $375 million from SoftBank.",
         confidence="verified", url=W + "Zume"),
    dict(id="anki", name="Anki", value=182.5, display="$182.5M", years="2010 – 2019",
         epitaph="Adorable robots. One missed round.",
         basis="Total funding of $182.5 million before going bankrupt in April 2019.",
         confidence="verified", url=W + "Anki_(American_company)"),
    dict(id="quirky", name="Quirky", value=169.5, display="$169.5M", years="2009 – 2015",
         epitaph="Everyone's invention, no one's business.",
         basis="Four rounds: $6.5 million, $16 million, $68 million and $79 million.",
         confidence="verified", url=W + "Quirky_(company)"),
    dict(id="boo", name="Boo.com", value=135, display="$135M", years="1999 – 2000",
         epitaph="Fashion for dial-up.",
         basis="Spent $135 million of venture capital in about 18 months before liquidation in May 2000.",
         confidence="verified", url=W + "Boo.com"),
    dict(id="munchery", name="Munchery", value=125, display="$125M", years="2010 – 2019",
         epitaph="Dinner arrived. Profit never did.",
         basis="Investors sank $125 million into the company before it shut down abruptly in January 2019.",
         confidence="verified", url=W + "Munchery"),
    dict(id="juicero", name="Juicero", value=120, display="$120M", years="d. 2017",
         epitaph="You could squeeze the bag by hand.",
         basis="Received $120 million in venture capital between 2014 and 2017.",
         confidence="verified", url=W + "Juicero"),
    dict(id="yik-yak", name="Yik Yak", value=71.5, display="$71.5M+", years="2013 – 2017",
         epitaph="Anonymous, then absent.",
         basis="2014 rounds of $1.5 million, $10 million and over $60 million. The original app went offline in May 2017.",
         confidence="verified", url=W + "Yik_Yak"),
    dict(id="shyp", name="Shyp", value=62.1, display="$62.1M", years="2013 – 2018",
         epitaph="Shipping on demand, demand on hold.",
         basis="Raised a total of $62.1 million in venture capital.",
         confidence="verified", url=W + "Shyp"),
    dict(id="color", name="Color", value=41, display="$41M", years="2011 – 2012",
         epitaph="$41 million before a single user.",
         basis="$41 million before launch: $25 million from Sequoia, $9 million from Bain and $7 million in venture debt.",
         confidence="verified", url=W + "Color_Labs"),
    dict(id="homejoy", name="Homejoy", value=38, display="~$38M", years="2010 – 2015",
         epitaph="Clean homes, messy margins.",
         basis="Around $38 million across its Series A and B rounds.",
         confidence="verified", url=W + "Homejoy"),
]

GRAVEYARD_UNCERTAIN: list[dict] = [
    dict(name="Kozmo.com", claim="Raised 'probably about $250 million'; the source itself hedges the total.",
         url=W + "Kozmo.com"),
    dict(name="Solyndra", claim="A $535 million federal loan guarantee plus at least $198 million private money; "
         "a loan guarantee is not venture funding, so it is not comparable.", url=W + "Solyndra"),
]

GRAVEYARD_CONFLICTS = [
    "Webvan: venture capital alone was $396M+; the $771M figure adds $375M from its IPO. The game uses the combined figure and says so.",
    "Katerra: the $2B+ figure is SoftBank's reported investment only, so total funding was higher. Marked 'reported'.",
    "Theranos, Hyperloop One, Zume and Yik Yak are lower bounds ('more than'), so pairs closer than 25% are never asked.",
]

GRAVEYARD_SCENES = [
    ("They raised billions.", "hero", "Some of the best-funded companies in history are buried here."),
    ("$1.75 billion. Eight months.", "ill_stone", "Quibi raised one point seven five billion dollars, and lasted eight months after launch."),
    ("$700 million. No working test.", "ill_row", "Theranos took more than seven hundred million, for a blood test that never worked."),
    ("$120 million. For a juice bag.", "ill_city", "Juicero spent a hundred and twenty million on a press you could beat with your hands."),
    ("Who burned more?", "background", "Sixteen headstones. Two at a time. You decide which one burned more money."),
    ("Startup Graveyard", "thumbnail", "Walk the Startup Graveyard. Play it now."),
]

GRAVEYARD_RANKS = [
    {"min": 0, "title": "Fresh Money", "line": "You would have funded all of them."},
    {"min": 4, "title": "Angel of Death", "line": "You can smell a bad round, sometimes."},
    {"min": 7, "title": "Liquidator", "line": "You know where the bodies are buried."},
    {"min": 10, "title": "The Undertaker", "line": "Nothing gets past you. Not even $2 billion."},
]

REFERENCES: dict[str, list[Reference]] = {
    "noir-editorial": [
        Reference(id="fb-noir-1", title="Investigative longread cover", category="Editorial & Print",
                  description="Full-bleed black cover, one oversized serif headline set flush left, a hairline rule and a small mono dateline.",
                  takeaway="One enormous headline and nothing competing with it reads as authority.",
                  palette=["#0b0a0f", "#f1ecf7", "#9d7bd8"], tags=["dark", "editorial", "serif", "high-contrast"]),
        Reference(id="fb-noir-2", title="Documentary title sequence", category="Motion",
                  description="Slow push-in on a dim wide shot, title in a condensed serif fading up over haze, heavy grain.",
                  takeaway="Slow camera moves and grain make still images feel filmed.",
                  palette=["#17151d", "#5b4a80", "#f1ecf7"], tags=["cinematic", "grain", "moody"]),
        Reference(id="fb-noir-3", title="Financial data obituary", category="Data Visualization",
                  description="Figures set in mono at headline scale, each with a one-line caption and a source footnote.",
                  takeaway="Treat the number as the hero and the label as the caption.",
                  palette=["#0b0a0f", "#9a93a8", "#b9f0c3"], tags=["mono", "figures", "restrained"]),
        Reference(id="fb-noir-4", title="Memorial plaque identity", category="Branding",
                  description="Engraved capitals with wide tracking on stone-toned panels, thin inset borders, dates in small caps.",
                  takeaway="Wide-tracked capitals and inset borders make a card feel carved, not printed.",
                  palette=["#2a2733", "#9a93a8", "#f1ecf7"], tags=["engraved", "stone", "tracking"]),
        Reference(id="fb-noir-5", title="Two-up versus card layout", category="UI & Product",
                  description="Two equal cards side by side with one question above; the chosen card lifts and the other dims.",
                  takeaway="A binary choice needs two equal targets and one unmistakable state change.",
                  palette=["#17151d", "#9d7bd8", "#ff7d7d"], tags=["mobile", "game", "binary-choice"]),
        Reference(id="fb-noir-6", title="Violet haze night photography", category="Photography",
                  description="Backlit fog between silhouetted layers, single cold light source, purple shadows.",
                  takeaway="Depth comes from layered silhouettes separated by haze, not from detail.",
                  palette=["#0b0a0f", "#5b4a80", "#9d7bd8"], tags=["night", "fog", "silhouette"]),
    ],
    "neon-arcade": [
        Reference(id="fb-neon-1", title="Arcade cabinet marquee", category="Graphics",
                  description="Magenta and cyan outlines on near-black, chunky display type with a hard drop shadow.",
                  takeaway="Two saturated accents on black are enough; a third reads as noise.",
                  palette=["#07061a", "#ff4fd8", "#35e0ff"], tags=["neon", "arcade", "outline"]),
        Reference(id="fb-neon-2", title="High-score table", category="UI & Product",
                  description="Mono figures right-aligned in rows, the current row blinking, streak counter top right.",
                  takeaway="Score belongs in mono so digits never shift while counting.",
                  palette=["#141033", "#f4f1ff", "#7dffb0"], tags=["mono", "score", "game"]),
        Reference(id="fb-neon-3", title="Synthwave horizon poster", category="Illustration",
                  description="Perspective grid running to a glowing horizon, sun cut by horizontal bars.",
                  takeaway="A horizon line gives flat graphics a place to stand.",
                  palette=["#231a55", "#ff4fd8", "#35e0ff"], tags=["grid", "horizon", "retro"]),
        Reference(id="fb-neon-4", title="Versus screen", category="Motion",
                  description="Two contenders slide in from opposite edges and lock with a flash.",
                  takeaway="Entrances from opposite sides set up a contest before any text is read.",
                  palette=["#07061a", "#ff6b6b", "#35e0ff"], tags=["versus", "transition"]),
    ],
    "paper-archive": [
        Reference(id="fb-paper-1", title="Broadsheet front page", category="Editorial & Print",
                  description="Serif nameplate, column rules, one dominant headline and a boxed figure.",
                  takeaway="Column rules and a boxed figure make data read as reporting.",
                  palette=["#efe7d8", "#1d1a16", "#8c2f23"], tags=["newspaper", "serif", "rules"]),
        Reference(id="fb-paper-2", title="Case file folder", category="Branding",
                  description="Manila tabs, typewriter labels, an oxblood rubber stamp set at an angle.",
                  takeaway="One rotated stamp breaks the grid and marks a verdict.",
                  palette=["#e4d9c4", "#6e6557", "#a3261b"], tags=["archive", "stamp", "mono"]),
        Reference(id="fb-paper-3", title="Index card catalogue", category="UI & Product",
                  description="Stacked cards with ruled lines, a typed heading and a handwritten total.",
                  takeaway="Cards that look filed invite being pulled out and compared.",
                  palette=["#cdbfa5", "#1d1a16", "#c9a34a"], tags=["cards", "ruled", "catalogue"]),
        Reference(id="fb-paper-4", title="Halftone portrait series", category="Photography",
                  description="Coarse halftone images in a single ink colour on cream stock.",
                  takeaway="One ink colour unifies images from unrelated sources.",
                  palette=["#efe7d8", "#1d1a16", "#2f6b3c"], tags=["halftone", "one-colour"]),
    ],
}

EXAMPLE_PROMPTS = [
    "Create a premium interactive documentary about the world's most expensive failed startups.",
    "A competitive guessing game about startups that burned the most investor money. Dark and cinematic.",
    "Turn the dot-com crash into a newspaper-archive trivia experience for founders.",
]


def is_graveyard(text: str) -> bool:
    t = text.lower()
    return any(w in t for w in ("startup", "start-up", "dot-com", "dotcom", "venture", "founder", "unicorn"))
