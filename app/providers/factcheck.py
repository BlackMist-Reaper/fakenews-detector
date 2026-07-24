"""Google Fact Check Tools API provider.

Docs: https://developers.google.com/fact-check/tools/api/reference/rest/v1alpha1/claims/search

Returns published fact-checks matching a claim. When no API key is configured
the provider is a no-op and returns an empty list.
"""

import httpx

from app.config import Settings
from app.models import Evidence

_ENDPOINT = "https://factchecktools.googleapis.com/v1alpha1/claims:search"

# Map free-text textual ratings to a normalised truthfulness in [0, 1].
_NEGATIVE_TERMS = ("false", "fake", "pants on fire", "incorrect", "misleading", "no evidence")
_POSITIVE_TERMS = ("true", "correct", "accurate", "mostly true")


def rating_to_truthfulness(rating: str | None) -> float | None:
    """Best-effort mapping of a textual verdict to a 0-1 truthfulness score."""
    if not rating:
        return None
    lowered = rating.lower()
    if any(term in lowered for term in _NEGATIVE_TERMS):
        return 0.1
    if "half" in lowered or "mixture" in lowered or "partly" in lowered:
        return 0.5
    if any(term in lowered for term in _POSITIVE_TERMS):
        return 0.9
    return None


async def search_claims(
    query: str, settings: Settings, max_results: int = 5
) -> tuple[list[Evidence], list[float]]:
    """Search for published fact-checks matching ``query``.

    Returns a tuple of (evidence items, list of truthfulness scores in 0-1).
    """
    if not settings.factcheck_enabled or not query.strip():
        return [], []

    params = {
        "key": settings.google_factcheck_api_key,
        "query": query[:512],
        "languageCode": "en",
        "pageSize": max_results,
    }
    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
            resp = await client.get(_ENDPOINT, params=params)
            resp.raise_for_status()
            payload = resp.json()
    except httpx.HTTPError:
        return [], []

    evidence: list[Evidence] = []
    truthfulness: list[float] = []
    for claim in payload.get("claims", [])[:max_results]:
        claim_text = claim.get("text")
        for review in claim.get("claimReview", []):
            publisher = review.get("publisher", {}).get("name") or "Unknown fact-checker"
            rating = review.get("textualRating")
            evidence.append(
                Evidence(
                    source=publisher,
                    title=review.get("title") or claim_text,
                    url=review.get("url"),
                    rating=rating,
                    snippet=claim_text,
                )
            )
            score = rating_to_truthfulness(rating)
            if score is not None:
                truthfulness.append(score)
    return evidence, truthfulness
