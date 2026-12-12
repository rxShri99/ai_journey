from __future__ import annotations

import time
import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

StageStatus = Literal["pending", "running", "done", "error", "awaiting_approval"]
ProviderMode = Literal["live", "mock"]


def new_id() -> str:
    return uuid.uuid4().hex[:10]


class Brief(BaseModel):
    idea: str = Field(min_length=3, max_length=2000)
    audience: str = ""
    style: str = "auto"
    output_format: str = "auto"
    tone: str = ""
    interaction: str = "auto"
    question_count: int = Field(default=10, ge=5, le=20)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    format: Literal["auto", "duel", "lineup", "pricetag"] = "auto"
    aesthetic: str = Field(default="", max_length=400)
    angle: str = Field(default="", max_length=400)
    voice: str = Field(default="", max_length=400)
    experience: str = Field(default="", max_length=600)
    answers: list[dict[str, str]] = []


class BriefingOption(BaseModel):
    label: str
    value: str
    hint: str = ""


class BriefingQuestion(BaseModel):
    id: str
    field: Literal["aesthetic", "format", "experience", "angle", "voice"]
    agent: str
    tool: str
    question: str
    options: list[BriefingOption]


class Briefing(BaseModel):
    idea: str
    questions: list[BriefingQuestion]
    mode: ProviderMode


class BriefingRequest(BaseModel):
    idea: str = Field(min_length=3, max_length=2000)


class Reference(BaseModel):
    id: str
    title: str
    category: str = ""
    description: str = ""
    takeaway: str = ""
    relevance: str = ""
    palette: list[str] = []
    tags: list[str] = []
    image_url: str | None = None
    source_url: str | None = None


class Moodboard(BaseModel):
    query: str
    references: list[Reference]
    principles: list[str]
    provider: str
    mode: ProviderMode


class PaletteColor(BaseModel):
    name: str
    hex: str
    role: str


class Typography(BaseModel):
    display: str
    body: str
    mono: str
    notes: str


class AssetRequirement(BaseModel):
    key: str
    kind: Literal["image", "video", "audio"]
    role: str
    aspect: str
    prompt: str


class CreativeDirection(BaseModel):
    concept_name: str
    tagline: str
    summary: str
    art_direction: str
    theme: str
    palette: list[PaletteColor]
    typography: Typography
    visual_language: list[str]
    story_structure: list[str]
    interaction_concept: str
    experience_format: str
    format_key: str = "duel"
    display_font: str = "editorial-serif"
    bespoke: bool = False
    family: str = ""
    kind: str = ""
    hook: str = ""
    action: str = ""
    payoff: str = ""
    share_motive: str = ""
    data_need: str = "numbers"
    research_brief: str = ""
    narrator_name: str = ""
    narrator_role: str = ""
    narrator_look: str = ""
    style_prompt: str
    asset_requirements: list[AssetRequirement]
    decisions: list[str] = []
    mode: ProviderMode = "mock"


class Fact(BaseModel):
    subject: str
    claim: str
    value: float | None = None
    unit: str = ""
    display: str = ""
    source_url: str
    source_title: str = ""
    confidence: Literal["verified", "reported", "uncertain"] = "reported"
    note: str = ""
    meta: dict[str, Any] = {}


class SourceDoc(BaseModel):
    url: str
    title: str = ""
    snippet: str = ""


class Research(BaseModel):
    topic: str
    queries: list[str]
    sources: list[SourceDoc]
    facts: list[Fact]
    conflicts: list[str] = []
    assumptions: list[str] = []
    provider: str
    mode: ProviderMode
    metric: str = ""
    question: str = ""


class Scene(BaseModel):
    narration: str
    on_screen: str
    asset_key: str


class Item(BaseModel):
    id: str
    name: str
    value: float
    display: str
    years: str = ""
    epitaph: str = ""
    explanation: str = ""
    source_url: str
    source_title: str = ""


class Script(BaseModel):
    title: str
    hook: str
    question: str
    outline: list[str]
    scenes: list[Scene]
    captions: list[str]
    items: list[Item]
    ranks: list[dict[str, Any]]
    share_caption: str
    labels: dict[str, str] = {}
    mode: ProviderMode = "mock"


class Asset(BaseModel):
    key: str
    kind: Literal["image", "video", "audio"]
    role: str
    aspect: str
    prompt: str
    status: Literal["pending", "running", "done", "error"] = "pending"
    provider: str = ""
    model: str = ""
    mode: ProviderMode = "mock"
    path: str | None = None
    url: str | None = None
    params: dict[str, Any] = {}
    request_id: str | None = None
    attempts: int = 0
    error: str | None = None
    seed: int = 0
    updated_at: float = 0


class ExperienceSpec(BaseModel):
    title: str
    hook: str
    question: str
    format: str
    theme: str
    palette: dict[str, str]
    items: list[Item]
    question_count: int
    difficulty: str
    ranks: list[dict[str, Any]]
    share_caption: str
    unit_label: str = ""
    labels: dict[str, str] = {}
    preview_pair: list[str] = []
    format_key: str = "duel"
    preview_ids: list[str] = []
    preview_options: list[str] = []
    display: dict[str, Any] = {}
    bespoke: bool = False
    kind: str = ""
    summary: str = ""


class Experience(BaseModel):
    spec: ExperienceSpec
    bundle_dir: str
    index_url: str
    preview_url: str
    zip_url: str | None = None
    files: int = 0
    bytes: int = 0
    notes: list[str] = []


class ReviewIssue(BaseModel):
    area: str
    severity: Literal["info", "warn", "fail"]
    message: str
    fix: str = ""
    fixed: bool = False


class Review(BaseModel):
    score: int
    passed: bool
    issues: list[ReviewIssue]
    checks: list[str]
    refinements: list[str] = []


class Publish(BaseModel):
    status: Literal["not_ready", "ready", "publishing", "draft", "posted", "error"] = "not_ready"
    mode: ProviderMode = "mock"
    handle: str | None = None
    caption: str = ""
    check: dict[str, Any] | None = None
    receipt: dict[str, Any] | None = None
    url: str | None = None
    error: str | None = None
    guest: bool = False
    expires_at: str | None = None


class Stage(BaseModel):
    key: str
    agent: str
    tool: str
    description: str
    status: StageStatus = "pending"
    mode: ProviderMode | None = None
    detail: str = ""
    log: list[str] = []
    error: str | None = None
    started_at: float | None = None
    finished_at: float | None = None


class Project(BaseModel):
    id: str = Field(default_factory=new_id)
    created_at: float = Field(default_factory=time.time)
    brief: Brief
    status: Literal["queued", "running", "done", "error"] = "queued"
    stages: list[Stage] = []
    moodboard: Moodboard | None = None
    direction: CreativeDirection | None = None
    research: Research | None = None
    script: Script | None = None
    assets: list[Asset] = []
    experience: Experience | None = None
    review: Review | None = None
    publish: Publish = Field(default_factory=Publish)
    remix_of: str | None = None
    notices: list[str] = []
    change_request: str = ""


class RemixRequest(BaseModel):
    difficulty: Literal["easy", "medium", "hard"] | None = None
    theme: str | None = None
    question_count: int | None = Field(default=None, ge=5, le=20)
    format: Literal["duel", "lineup", "pricetag"] | None = None


class RefineRequest(BaseModel):
    instruction: str = Field(min_length=2, max_length=1000)


class IntentRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class PublishRequest(BaseModel):
    caption: str = Field(min_length=1, max_length=200)
    approved: bool
    post: bool = False


class VoiceTurn(BaseModel):
    session_id: str | None = None
    message: str = ""


class VoiceReply(BaseModel):
    session_id: str
    reply: str
    done: bool = False
    brief: Brief | None = None
    provider: str
    mode: ProviderMode
