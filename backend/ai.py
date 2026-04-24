import logging
from typing import Any

import httpx

from backend.ai_config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL, OPENROUTER_MODEL

log = logging.getLogger(__name__)

CHAT_URL = f"{OPENROUTER_BASE_URL}/chat/completions"


async def chat(messages: list[dict[str, Any]]) -> str:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not configured")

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
