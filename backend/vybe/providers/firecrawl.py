"""Firecrawl v2 search (https://docs.firecrawl.dev/api-reference/endpoint/search)."""
from __future__ import annotations

import httpx

from ..config import get_settings
from ..models import SourceDoc

API = "https://api.firecrawl.dev/v2/search"


def live() -> bool:
    s = get_settings()
    return not s.vybe_demo_mode and (bool(s.firecrawl_api_key) or s.firecrawl_keyless)


async def search(query: str, limit: int = 4, markdown: bool = False) -> list[SourceDoc]:
    s = get_settings()
    headers = {"Authorization": f"Bearer {s.firecrawl_api_key}"} if s.firecrawl_api_key else {}
    payload: dict = {"query": query, "limit": limit}
    if markdown:
        payload["scrapeOptions"] = {"formats": ["markdown"], "onlyMainContent": True}
    async with httpx.AsyncClient(timeout=45) as client:
        r = await client.post(API, json=payload, headers=headers)
        r.raise_for_status()
        body = r.json()
    if not body.get("success"):
        raise RuntimeError(body.get("error") or "Firecrawl search failed")
    docs = []
    for hit in (body.get("data") or {}).get("web") or []:
        meta = hit.get("metadata") or {}
        url = hit.get("url") or meta.get("sourceURL") or meta.get("url")
        if not url:
            continue
        text = hit.get("markdown") or hit.get("description") or meta.get("description") or ""
        docs.append(SourceDoc(url=url, title=hit.get("title") or meta.get("title") or "", snippet=text[:120000] if markdown else text[:6000]))
    return docs
