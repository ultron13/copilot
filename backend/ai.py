import json
import logging
from typing import Any, Union

from pydantic import BaseModel

from backend.ai_config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL, OPENROUTER_MODEL

log = logging.getLogger(__name__)

CHAT_URL = f"{OPENROUTER_BASE_URL}/chat/completions"


class CardCreate(BaseModel):
    column_id: int
    title: str
    details: str = ""


class CardUpdate(BaseModel):
    card_id: int
    title: str | None = None
    details: str | None = None


class CardMove(BaseModel):
    card_id: int
    target_column_id: int
    position: int


class CardDelete(BaseModel):
    card_id: int


class ColumnRename(BaseModel):
    column_id: int
    title: str


class AiResponse(BaseModel):
    message: str
    actions: list[Union[CardCreate, CardUpdate, CardMove, CardDelete, ColumnRename]] = []


async def chat(messages: list[dict[str, Any]]) -> str:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not configured")

    import httpx

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    body = {
        "model": OPENROUTER_MODEL,
        "messages": messages,
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(CHAT_URL, headers=headers, json=body, timeout=60.0)
        response.raise_for_status()
        data = response.json()

    return data["choices"][0]["message"]["content"]


async def structured_chat(messages: list[dict[str, Any]]) -> AiResponse:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not configured")

    import httpx

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    body = {
        "model": OPENROUTER_MODEL,
        "messages": messages,
        "response_format": {"type": "json_object"},
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(CHAT_URL, headers=headers, json=body, timeout=60.0)
        response.raise_for_status()
        data = response.json()

    content = data["choices"][0]["message"]["content"]
    try:
        parsed = json.loads(content)
        return AiResponse.model_validate(parsed)
    except Exception as exc:
        log.warning("Failed to parse AI response as AiResponse: %s — content: %s", exc, content)
        return AiResponse(message=content, actions=[])
