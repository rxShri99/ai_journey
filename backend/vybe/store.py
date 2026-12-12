from __future__ import annotations

import sqlite3
import threading

from .config import get_settings
from .models import Project

_lock = threading.Lock()


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(get_settings().db_path)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, created_at REAL, title TEXT, status TEXT, state TEXT)"
    )
    return conn


def save(project: Project) -> None:
    title = project.direction.concept_name if project.direction else project.brief.idea[:80]
    with _lock, _conn() as conn:
        conn.execute(
            "INSERT INTO projects (id, created_at, title, status, state) VALUES (?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET title=excluded.title, status=excluded.status, state=excluded.state",
            (project.id, project.created_at, title, project.status, project.model_dump_json()),
        )


def load(project_id: str) -> Project | None:
    with _lock, _conn() as conn:
        row = conn.execute("SELECT state FROM projects WHERE id=?", (project_id,)).fetchone()
    return Project.model_validate_json(row[0]) if row else None


def list_projects() -> list[dict]:
    with _lock, _conn() as conn:
        rows = conn.execute(
            "SELECT id, created_at, title, status FROM projects ORDER BY created_at DESC LIMIT 30"
        ).fetchall()
    return [dict(zip(("id", "created_at", "title", "status"), r)) for r in rows]
