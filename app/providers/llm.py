"""LLM analysis provider (OpenAI or Anthropic) with graceful degradation.

The model is asked to return strict JSON describing a credibility assessment.
When no provider/key is configured, ``analyze`` returns ``None`` and the caller
falls back to heuristic-only scoring.
"""

import json
from dataclasses import dataclass

import httpx

from app.config import Settings

_SYSTEM_PROMPT = (
    "You are a meticulous misinformation analyst. Assess the factual credibility of the "
    "content the user provides. Consider verifiable facts, internal consistency, emotional "
    "or sensational language, presence of citations, and known misinformation patterns. "
    "Do not use outside knowledge you are unsure about; prefer 'uncertain' over guessing. "
    "Respond ONLY with a compact JSON object with keys: "
    "credibility_score (integer 0-100, higher = more credible), "
    "confidence (number 0-1), "
    "reasoning (one or two sentences), "
    "red_flags (array of short strings)."
)


@dataclass
class LLMAssessment:
    credibility_score: float
    confidence: float
    reasoning: str
    red_flags: list[str]


def _parse_response(raw: str) -> LLMAssessment | None:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        raw = raw.split("\n", 1)[-1] if "\n" in raw else raw
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        data = json.loads(raw[start : end + 1])
    except json.JSONDecodeError:
        return None
    try:
        score = float(data["credibility_score"])
        confidence = float(data.get("confidence", 0.5))
    except (KeyError, TypeError, ValueError):
        return None
    red_flags = data.get("red_flags") or []
    if not isinstance(red_flags, list):
        red_flags = [str(red_flags)]
    return LLMAssessment(
        credibility_score=max(0.0, min(100.0, score)),
        confidence=max(0.0, min(1.0, confidence)),
        reasoning=str(data.get("reasoning", "")).strip(),
        red_flags=[str(f) for f in red_flags][:8],
    )


async def _call_openai(content: str, settings: Settings) -> str | None:
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    body = {
        "model": settings.openai_model,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }
    async with httpx.AsyncClient(timeout=settings.http_timeout_seconds * 3) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions", headers=headers, json=body
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


async def _call_anthropic(content: str, settings: Settings) -> str | None:
    headers = {
        "x-api-key": settings.anthropic_api_key or "",
        "anthropic-version": "2023-06-01",
    }
    body = {
        "model": settings.anthropic_model,
        "max_tokens": 1024,
        "system": _SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": content}],
    }
    async with httpx.AsyncClient(timeout=settings.http_timeout_seconds * 3) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages", headers=headers, json=body
        )
        resp.raise_for_status()
        return resp.json()["content"][0]["text"]


async def analyze(content: str, settings: Settings) -> LLMAssessment | None:
    """Run the LLM credibility analysis, or return ``None`` if unavailable."""
    if not settings.llm_enabled or not content.strip():
        return None
    prompt = f"Content to assess:\n\n{content[: settings.max_content_chars]}"
    try:
        if settings.llm_provider == "openai":
            raw = await _call_openai(prompt, settings)
        elif settings.llm_provider == "anthropic":
            raw = await _call_anthropic(prompt, settings)
        else:
            return None
    except (httpx.HTTPError, KeyError, IndexError):
        return None
    if raw is None:
        return None
    return _parse_response(raw)
