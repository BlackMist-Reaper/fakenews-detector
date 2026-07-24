"""Signal aggregation and lightweight heuristic text analysis.

The heuristic analyzer provides a credibility signal from linguistic cues alone,
so the service is useful even without an LLM. It is deliberately conservative:
it nudges the score rather than making strong claims.
"""

import re

from app.models import Signal, Verdict

SENSATIONAL_TERMS = (
    "shocking",
    "you won't believe",
    "miracle",
    "cure",
    "secret",
    "they don't want you to know",
    "exposed",
    "banned",
    "hoax",
    "urgent",
    "breaking",
    "wake up",
    "mainstream media",
    "big pharma",
    "100% proven",
    "doctors hate",
)

CLICKBAIT_PATTERNS = (
    r"!{2,}",  # multiple exclamation marks
    r"\?{2,}",  # multiple question marks
    r"\b(share|forward)\s+(this|now|before)\b",
)


def analyze_text_heuristics(text: str) -> Signal:
    """Score text on linguistic misinformation cues (0-100, higher = credible)."""
    if not text.strip():
        return Signal(
            name="language_heuristics",
            score=50.0,
            weight=0.5,
            detail="No text available for linguistic analysis.",
        )

    lowered = text.lower()
    hits: list[str] = []

    sensational = [t for t in SENSATIONAL_TERMS if t in lowered]
    if sensational:
        hits.append(f"sensational phrasing ({', '.join(sensational[:4])})")

    for pattern in CLICKBAIT_PATTERNS:
        if re.search(pattern, lowered):
            hits.append("clickbait punctuation/urgency")
            break

    letters = [c for c in text if c.isalpha()]
    if letters:
        caps_ratio = sum(c.isupper() for c in letters) / len(letters)
        if caps_ratio > 0.3 and len(letters) > 40:
            hits.append("excessive capitalisation")

    penalty = min(35.0, 9.0 * len(hits))
    score = 60.0 - penalty
    detail = (
        "No strong sensational/clickbait cues detected."
        if not hits
        else "Detected " + "; ".join(hits) + "."
    )
    return Signal(
        name="language_heuristics",
        score=max(0.0, min(100.0, score)),
        weight=0.8,
        detail=detail,
    )


def aggregate(signals: list[Signal]) -> float:
    """Weighted mean of signal scores, clamped to 0-100."""
    total_weight = sum(s.weight for s in signals)
    if total_weight == 0:
        return 50.0
    weighted = sum(s.score * s.weight for s in signals) / total_weight
    return round(max(0.0, min(100.0, weighted)), 1)


def to_verdict(score: float) -> Verdict:
    if score >= 65:
        return Verdict.likely_credible
    if score <= 40:
        return Verdict.likely_false
    return Verdict.uncertain


def compute_confidence(signals: list[Signal], has_external: bool) -> float:
    """Confidence rises with number of signals and external corroboration."""
    base = min(0.5, 0.12 * len(signals))
    if has_external:
        base += 0.35
    return round(min(0.95, 0.2 + base), 2)
