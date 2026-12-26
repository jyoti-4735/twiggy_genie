import asyncio

import httpx

from app.core.config import settings


class LLMError(Exception):
    pass


class LLM:
    """Minimal client for an OpenAI-compatible chat completions API."""

    async def complete(self, messages: list[dict], tools: list[dict]) -> tuple[dict, dict]:
        key = settings.llm_api_key or settings.gemini_api_key
        if not key:
            raise LLMError("No API key. Put GEMINI_API_KEY in backend/.env and restart.")
        body = {"model": settings.llm_model, "messages": messages, "tools": tools}
        async with httpx.AsyncClient(timeout=60) as http:
            for attempt in range(4):
                try:
                    res = await http.post(f"{settings.llm_base_url}/chat/completions", json=body,
                                          headers={"Authorization": f"Bearer {key}"})
                except httpx.HTTPError as exc:
                    res, problem = None, type(exc).__name__
                if res is not None:
                    if res.status_code == 200:
                        data = res.json()
                        return data["choices"][0]["message"], data.get("usage") or {}
                    problem = f"HTTP {res.status_code}: {res.text[:300]}"
                    if res.status_code not in (429, 500, 502, 503):
                        break
                await asyncio.sleep(2 ** attempt * 2)
        raise LLMError(f"The model request failed ({problem}).")
