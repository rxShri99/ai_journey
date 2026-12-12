"""Differ's local helper (https://github.com/sky-valley/differ-plugin), run as a subprocess."""
from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
from pathlib import Path

from ..config import get_settings


def available() -> bool:
    return get_settings().differ_helper.exists() and shutil.which("node") is not None


SESSION = re.compile(r"[a-f0-9-]{16,64}")


def account_file(session: str | None) -> Path:
    """Each browser gets its own Differ credentials file, so visitors never share an account.

    The machine's own connection (~/.config/differ) is never used by the app.
    """
    name = session if session and SESSION.fullmatch(session) else "anonymous"
    folder = get_settings().vybe_data_dir / "differ"
    folder.mkdir(parents=True, exist_ok=True)
    folder.chmod(0o700)
    return folder / f"{name}.json"


async def _run(*args: str, session: str | None = None, timeout: float = 120) -> dict:
    proc = await asyncio.create_subprocess_exec(
        "node",
        str(get_settings().differ_helper),
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env={**os.environ, "DIFFER_CONFIG": str(account_file(session))},
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout)
    except asyncio.TimeoutError:
        proc.kill()
        raise RuntimeError(f"Differ helper timed out running {args[0]}")
    text = (out.decode() or err.decode()).strip()
    try:
        data = json.loads(text.splitlines()[-1]) if text else {}
    except json.JSONDecodeError:
        data = {"raw": text[-2000:]}
    if not isinstance(data, dict):
        data = {"result": data}
    data["_exit"] = proc.returncode
    return data


async def connection(session: str | None) -> dict:
    if not session or not SESSION.fullmatch(session):
        return {"state": "guest"}
    return await _run("connection-status", session=session, timeout=30)


async def check(content_dir: Path) -> dict:
    return await _run("check", str(content_dir), timeout=60)


async def connect(session: str) -> dict:
    """Starts pairing: returns the private approval link, the code to check and how long the link lasts."""
    return await _run("connect", session=session, timeout=60)


async def disconnect(session: str) -> dict:
    return await _run("disconnect", session=session, timeout=60)


async def publish(content_dir: Path, caption: str, post: bool, session: str | None) -> dict:
    """Uploads a draft, or with post=True makes it public at once (only on the maker's explicit request)."""
    args = ["publish", str(content_dir), "--caption", caption] + (["--publish"] if post else [])
    return await _run(*args, session=session, timeout=180)
