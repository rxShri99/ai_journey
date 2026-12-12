from __future__ import annotations

from ..demo_data import REFERENCES
from ..models import Moodboard, Project
from ..providers import vasa
from ..themes import THEMES, pick_theme


def _why(ref, idea: str) -> str:
    lead = ref.takeaway or ref.description[:140]
    tags = ", ".join(ref.tags[:3])
    return f"Chosen for its {tags} treatment. {lead}" if tags else lead


async def run(project: Project, log) -> Moodboard:
    brief = project.brief
    theme = pick_theme(f"{brief.aesthetic} {brief.idea} {brief.tone}", brief.style)
    query = f"{brief.aesthetic[:150]}, editorial layout and typography" if brief.aesthetic else THEMES[theme]["pano_query"]
    refs, provider, mode = None, "Curated fallback references", "mock"
    if vasa.live():
        try:
            log(f"Searching PANO for “{query[:70]}…”")
            refs, tool = await vasa.search(query)
            provider, mode = f"PANO MCP ({tool})", "live"
        except Exception as e:
            log(f"PANO unavailable, using curated references: {e}")
            project.notices.append(f"VASA: {e}")
    if not refs:
        refs = [r.model_copy() for r in REFERENCES[theme]]
        log(f"Loaded {len(refs)} curated {THEMES[theme]['label'].lower()} references")
    for r in refs:
        r.relevance = _why(r, brief.idea)
    principles = [r.takeaway for r in refs if r.takeaway][:6]
    return Moodboard(query=query, references=refs, principles=principles, provider=provider, mode=mode)
