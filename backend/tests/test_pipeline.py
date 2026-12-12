from pathlib import Path

from vybe import orchestrator
from vybe.agents.experience_designer import pairs_in_band, ratio
from vybe.demo_data import GRAVEYARD_ITEMS
from vybe.models import Brief, Item, RemixRequest

IDEA = "Create a premium interactive documentary about the world's most expensive failed startups."


def _items():
    return [Item(id=i["id"], name=i["name"], value=i["value"], display=i["display"], source_url=i["url"]) for i in GRAVEYARD_ITEMS]


def test_dataset_is_sourced_and_unique():
    assert len(GRAVEYARD_ITEMS) >= 11
    assert len({i["id"] for i in GRAVEYARD_ITEMS}) == len(GRAVEYARD_ITEMS)
    assert all(i["url"].startswith("https://") and i["basis"] and i["value"] > 0 for i in GRAVEYARD_ITEMS)


def test_every_difficulty_has_enough_unambiguous_pairs():
    items = _items()
    for difficulty in ("easy", "medium", "hard"):
        band = pairs_in_band(items, difficulty)
        assert len(band) >= 20, difficulty
        assert all(ratio(a, b) >= 1.25 for a, b in band)


async def _finish(project):
    await orchestrator._tasks[project.id]
    return orchestrator.get(project.id)


async def test_demo_pipeline_end_to_end():
    project = await _finish(orchestrator.create(Brief(idea=IDEA)))
    assert project.status == "done", [(s.key, s.error) for s in project.stages if s.error]
    assert [s.status for s in project.stages][-1] == "awaiting_approval"
    assert project.research.mode == "mock" and project.moodboard.mode == "mock"
    assert all(a.status == "done" and Path(a.path).exists() for a in project.assets if a.kind == "image")
    content = Path(project.experience.bundle_dir)
    for name in ("index.html", "preview.html", "spec.js", "game.js", "assets/bg.jpg", "assets/poster.jpg"):
        assert (content / name).exists(), name
    assert not (content / "data").exists()
    assert len(project.experience.spec.items) >= project.brief.question_count
    assert project.review.passed
    assert project.publish.status == "ready" and project.publish.receipt is None

    remix = await _finish(orchestrator.remix(project, RemixRequest(difficulty="hard", question_count=12, theme="neon-arcade")))
    assert remix.status == "done" and remix.remix_of == project.id
    assert remix.experience.spec.theme == "neon-arcade" and remix.experience.spec.question_count == 12
    assert orchestrator.get(project.id).experience.spec.theme == "noir-editorial"


async def test_other_formats_and_briefing():
    from vybe.agents import briefing
    from vybe.agents.experience_designer import capacity

    assert capacity(_items(), "lineup") >= 20 and capacity(_items(), "pricetag") >= 10
    b = await briefing.run(IDEA)
    assert [q.field for q in b.questions] == ["aesthetic", "format", "angle", "voice"]
    assert len({q.agent for q in b.questions}) == 4 and all(len(q.options) == 3 for q in b.questions)

    for fmt in ("lineup", "pricetag"):
        project = await _finish(orchestrator.create(Brief(idea=IDEA, format=fmt, aesthetic="Paper archive: cream newsprint")))
        assert project.status == "done", [(s.key, s.error) for s in project.stages if s.error]
        spec = project.experience.spec
        assert spec.format_key == fmt and spec.theme == "paper-archive" and spec.labels["question"]
        assert len(spec.preview_ids) == (3 if fmt == "lineup" else 1)
        assert project.review.passed
