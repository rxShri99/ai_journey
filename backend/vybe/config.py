from __future__ import annotations

import shutil
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = Path(__file__).resolve().parent / "templates"
FONTS = TEMPLATES / "experience" / "fonts"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_prefix="", extra="ignore")

    vybe_demo_mode: bool = False
    vybe_data_dir: Path = ROOT / "data"
    vybe_stage_delay: float = 0.9

    fal_key: str = ""
    fal_image_model: str = "fal-ai/flux/schnell"
    fal_video_model: str = ""
    fal_llm_model: str = "google/gemini-2.5-flash"
    fal_code_model: str = "anthropic/claude-sonnet-5"

    firecrawl_api_key: str = ""
    firecrawl_keyless: bool = True

    pano_api_key: str = ""
    pano_mcp_url: str = "https://mcp.vasa.works/mcp"

    polyai_api_key: str = ""
    polyai_base_url: str = "https://api.us-1.platform.polyai.app"
    polyai_account_id: str = ""
    polyai_project_id: str = ""
    polyai_agents_url: str = "https://api.studio.poly.ai"
    polyai_agent_id: str = ""

    differ_helper: Path = Path.home() / ".local/share/differ-plugin/differ/scripts/differ.cjs"

    @property
    def projects_dir(self) -> Path:
        return self.vybe_data_dir / "projects"

    @property
    def db_path(self) -> Path:
        return self.vybe_data_dir / "vybe.sqlite3"

    def integrations(self) -> dict[str, dict]:
        demo = self.vybe_demo_mode
        differ_ok = self.differ_helper.exists() and shutil.which("node") is not None
        polyai_ok = bool(self.polyai_api_key and (self.polyai_agent_id or (self.polyai_account_id and self.polyai_project_id)))

        def entry(name: str, live: bool, note: str) -> dict:
            return {"name": name, "mode": "live" if live and not demo else "mock", "note": note}

        return {
            "vasa": entry("VASA / Pano MCP", bool(self.pano_api_key), "PANO_API_KEY" if not self.pano_api_key else "connected"),
            "firecrawl": entry(
                "Firecrawl",
                bool(self.firecrawl_api_key) or self.firecrawl_keyless,
                "API key" if self.firecrawl_api_key else "keyless free tier" if self.firecrawl_keyless else "FIRECRAWL_API_KEY",
            ),
            "fal": entry("fal", bool(self.fal_key), "FAL_KEY" if not self.fal_key else "connected"),
            "polyai": entry("PolyAI", polyai_ok, "connected" if polyai_ok else "POLYAI_AGENT_ID (run scripts/polyai_setup.py)" if self.polyai_api_key else "POLYAI_API_KEY"),
            "differ": {
                "name": "Differ",
                "mode": "live" if differ_ok else "mock",
                "note": "local helper" if differ_ok else "helper not installed",
            },
        }


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.projects_dir.mkdir(parents=True, exist_ok=True)
    return s
