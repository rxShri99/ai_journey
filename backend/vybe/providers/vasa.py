"""PANO design reference library over MCP (https://pano.vasa.works/mcp).

The server's tools are discovered at runtime with list_tools; nothing about their
names or arguments is assumed beyond "a search tool that takes a text query".
"""
from __future__ import annotations

import json
import re
from typing import Any

from ..config import get_settings
from ..models import Reference


def live() -> bool:
    s = get_settings()
    return not s.vybe_demo_mode and bool(s.pano_api_key)


HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def _first(d: dict, *names: str) -> Any:
    for k, v in d.items():
        if any(n in k.lower() for n in names) and v:
            return v
    return None


def _records(node: Any) -> list[dict]:
    if isinstance(node, list) and node and all(isinstance(x, dict) for x in node):
        return node
    if isinstance(node, dict):
        for v in node.values():
            found = _records(v)
            if found:
                return found
    return []


def _section(body: str, name: str) -> str:
    m = re.search(rf"##\s*{name}\s*\n(.+?)(?=\n##|\Z)", body or "", re.S | re.I)
    return re.sub(r"…?\[truncated.*", "", m.group(1)).strip() if m else ""


def _to_reference(i: int, rec: dict, detail: dict | None = None) -> Reference:
    d = detail or {}
    body = d.get("body") or ""
    tags = [*(rec.get("style") or []), *(rec.get("mood") or []), *(rec.get("typography") or []), *(rec.get("tags") or [])]
    if not tags:
        t = _first(rec, "tags", "style", "mood") or []
        tags = t if isinstance(t, list) else [t]
    image = rec.get("image_url") or _first(rec, "image", "thumb", "preview")
    url = rec.get("source_url")
    palette = rec.get("palette") or list(dict.fromkeys(HEX.findall(json.dumps(rec))))
    return Reference(
        id=str(rec.get("id") or f"pano-{i}"),
        title=str(rec.get("title") or rec.get("name") or f"Reference {i + 1}")[:120],
        category=str(rec.get("category") or "").replace("-", " ")[:60],
        description=(d.get("summary") or _section(body, "Visual description") or str(rec.get("why") or ""))[:600],
        takeaway=_section(body, "Key takeaway")[:400],
        palette=[str(h) for h in palette][:6],
        tags=list(dict.fromkeys(str(t) for t in tags))[:8],
        image_url=image if isinstance(image, str) and image.startswith("http") else None,
        source_url=url if isinstance(url, str) and url.startswith("http") else None,
    )


def _json(result) -> Any:
    if result.structuredContent:
        return result.structuredContent
    return json.loads("".join(getattr(c, "text", "") for c in result.content))


async def search(query: str, limit: int = 6) -> tuple[list[Reference], str]:
    """Returns references and the name of the MCP tool that produced them."""
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    s = get_settings()
    headers = {"Authorization": f"Bearer {s.pano_api_key}"}
    async with streamablehttp_client(s.pano_mcp_url, headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            tool = next((t for t in tools if "search" in t.name.lower()), None)
            if tool is None:
                raise RuntimeError(f"PANO exposes no search tool (found: {[t.name for t in tools]})")
            props = (tool.inputSchema or {}).get("properties", {})
            qkey = next((k for k in props if k.lower() in ("query", "q", "text", "prompt")), None)
            if qkey is None:
                raise RuntimeError(f"PANO tool {tool.name} has no text query argument (has: {list(props)})")
            args: dict[str, Any] = {qkey: query}
            lkey = next((k for k in props if k.lower() in ("limit", "top_k", "count", "page_size")), None)
            if lkey:
                args[lkey] = limit
            if "verbose" in props:
                args["verbose"] = True
            result = await session.call_tool(tool.name, args)
            if result.isError:
                raise RuntimeError(f"PANO {tool.name} failed: {result.content}")
            recs = _records(_json(result))[:limit]
            if not recs:
                raise RuntimeError(f"PANO {tool.name} returned no references")
            details: dict[str, dict] = {}
            if any(t.name == "get_inspiration" for t in tools):
                for rec in recs:
                    try:
                        got = await session.call_tool("get_inspiration", {"id": rec["id"], "detail": "full"})
                        if not got.isError:
                            details[rec["id"]] = _json(got)
                    except Exception:
                        pass
            return [_to_reference(i, r, details.get(r.get("id"))) for i, r in enumerate(recs)], tool.name
