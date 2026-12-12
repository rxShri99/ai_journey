"""PolyAI conversation adapter.

Two documented routes, chosen by which credentials are set:
- Debug Chat API with a workspace key and POLYAI_AGENT_ID
  (https://docs.poly.ai/api-reference/debug-chat/introduction)
- Chat API with a connector key, POLYAI_ACCOUNT_ID and POLYAI_PROJECT_ID
  (https://docs.poly.ai/api-reference/chat/introduction)
"""
from __future__ import annotations

import httpx

from ..config import get_settings


def live() -> bool:
    s = get_settings()
    if s.vybe_demo_mode or not s.polyai_api_key:
        return False
    return bool(s.polyai_agent_id or (s.polyai_account_id and s.polyai_project_id))


def provider_name() -> str:
    return "PolyAI Debug Chat API" if get_settings().polyai_agent_id else "PolyAI Chat API"


async def _post(url: str, body: dict, header: str) -> dict:
    async with httpx.AsyncClient(timeout=45) as client:
        r = await client.post(url, json=body, headers={header: get_settings().polyai_api_key})
        r.raise_for_status()
        return r.json()


async def create() -> tuple[str, str]:
    s = get_settings()
    if s.polyai_agent_id:
        data = await _post(f"{s.polyai_agents_url}/v1/agents/{s.polyai_agent_id}/debug-chat", {"clientEnv": "sandbox"}, "x-api-key")
        return data["conversationId"], data.get("response", "")
    base = f"{s.polyai_base_url.rstrip('/')}/v1/{s.polyai_account_id}/{s.polyai_project_id}/chat"
    data = await _post(f"{base}/create", {"channel": "api"}, "X-API-KEY")
    return data["conversation_id"], data.get("response", "")


async def respond(conversation_id: str, message: str) -> tuple[str, bool]:
    s = get_settings()
    if s.polyai_agent_id:
        data = await _post(
            f"{s.polyai_agents_url}/v1/agents/{s.polyai_agent_id}/debug-chat/{conversation_id}",
            {"clientEnv": "sandbox", "message": message}, "x-api-key",
        )
        return data.get("response", ""), bool(data.get("conversationEnded"))
    base = f"{s.polyai_base_url.rstrip('/')}/v1/{s.polyai_account_id}/{s.polyai_project_id}/chat"
    data = await _post(f"{base}/respond", {"conversation_id": conversation_id, "message": message}, "X-API-KEY")
    return data.get("response", ""), bool(data.get("end_conversation"))
