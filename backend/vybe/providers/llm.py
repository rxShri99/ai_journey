"""Structured text generation through fal's any-llm endpoint (the only LLM route VYBE uses)."""
from __future__ import annotations

import json
import logging
import re
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from ..config import get_settings

log = logging.getLogger("vybe.llm")
T = TypeVar("T", bound=BaseModel)


def available() -> bool:
    s = get_settings()
    return bool(s.fal_key) and not s.vybe_demo_mode


def _extract_json(text: str) -> str:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if start >= 0 and end > start else text


async def complete_text(system: str, prompt: str, max_tokens: int = 16000, timeout: float = 420) -> str:
    """Long-form generation (code) through fal's OpenRouter endpoint with the model in FAL_CODE_MODEL."""
    import fal_client

    s = get_settings()
    client = fal_client.AsyncClient(key=s.fal_key)
    result = await client.subscribe(
        "openrouter/router",
        arguments={"prompt": prompt, "system_prompt": system, "model": s.fal_code_model, "max_tokens": max_tokens, "temperature": 0.8},
        client_timeout=timeout,
    )
    if result.get("error"):
        raise RuntimeError(f"{s.fal_code_model}: {result['error']}")
    return result.get("output") or ""


async def complete_json(system: str, prompt: str, model: type[T], retries: int = 1) -> T | None:
    """Returns a validated model, or None when no LLM is configured or the output never validates."""
    if not available():
        return None
    import fal_client

    s = get_settings()
    client = fal_client.AsyncClient(key=s.fal_key)
    schema = json.dumps(model.model_json_schema())
    full = f"{prompt}\n\nReply with one JSON object only, matching this JSON schema:\n{schema}"
    for attempt in range(retries + 1):
        try:
            result = await client.subscribe(
                "fal-ai/any-llm",
                arguments={"prompt": full, "system_prompt": system, "model": s.fal_llm_model, "temperature": 0.4},
                client_timeout=90,
            )
            return model.model_validate_json(_extract_json(result.get("output", "")))
        except ValidationError as e:
            full += f"\n\nYour previous reply failed validation: {str(e)[:600]}. Reply with corrected JSON only."
        except Exception as e:
            log.warning("LLM call failed (attempt %s): %s", attempt + 1, e)
    return None
