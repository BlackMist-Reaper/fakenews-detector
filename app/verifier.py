"""Orchestration: turn raw input into a :class:`VerifyResponse`."""

from urllib.parse import urlparse

from app.config import Settings
from app.models import Evidence, InputType, Signal, VerifyResponse
from app.providers import factcheck, llm
from app.scoring import aggregate, analyze_text_heuristics, compute_confidence, to_verdict
from app.services import credibility
from app.services.extraction import ExtractedContent, fetch_url, is_social_url


def _query_for_factcheck(title: str | None, text: str) -> str:
    if title:
        return title
    # Use the first sentence-ish chunk of the body as a claim query.
    snippet = text.strip().split("\n", 1)[0]
    return snippet[:300]


async def _build_response(
    input_type: InputType,
    content: ExtractedContent,
    source_host: str | None,
    settings: Settings,
) -> VerifyResponse:
    warnings = list(content.warnings)
    signals: list[Signal] = []
    evidence: list[Evidence] = []

    # 1. Source credibility (domain-based).
    domain_assessment = credibility.assess_domain(source_host or content.source_url)
    if source_host or content.source_url:
        signals.append(
            Signal(
                name="source_credibility",
                score=domain_assessment.score,
                weight=1.2,
                detail=domain_assessment.detail,
            )
        )

    analyzed_text = content.text or (content.title or "")

    # 2. Language heuristics (always available).
    signals.append(analyze_text_heuristics(analyzed_text))

    # 3. Fact-check database lookup (optional).
    fc_evidence, fc_scores = await factcheck.search_claims(
        _query_for_factcheck(content.title, analyzed_text), settings
    )
    evidence.extend(fc_evidence)
    has_external = bool(fc_evidence)
    if fc_scores:
        avg = sum(fc_scores) / len(fc_scores) * 100
        signals.append(
            Signal(
                name="fact_check_matches",
                score=avg,
                weight=2.0,
                detail=f"Found {len(fc_evidence)} published fact-check(s) for this claim.",
            )
        )
    elif settings.factcheck_enabled:
        warnings.append("No published fact-checks matched this claim.")

    # 4. LLM analysis (optional).
    llm_result = await llm.analyze(analyzed_text, settings)
    llm_summary = ""
    if llm_result is not None:
        signals.append(
            Signal(
                name="llm_analysis",
                score=llm_result.credibility_score,
                weight=1.6,
                detail=llm_result.reasoning or "LLM credibility assessment.",
            )
        )
        llm_summary = llm_result.reasoning
        for flag in llm_result.red_flags:
            evidence.append(Evidence(source="LLM analysis", snippet=flag, rating="red flag"))
    else:
        warnings.append(
            "LLM analysis is disabled; add an API key for deeper claim-level reasoning."
        )

    score = aggregate(signals)
    verdict = to_verdict(score)
    confidence = compute_confidence(signals, has_external or llm_result is not None)

    summary = llm_summary or (
        f"Assessed as {verdict.value.replace('_', ' ')} "
        f"(score {score}/100) from {len(signals)} signal(s)."
    )

    return VerifyResponse(
        input_type=input_type,
        analyzed_text=analyzed_text[:2000] or None,
        source_domain=domain_assessment.domain,
        credibility_score=score,
        verdict=verdict,
        confidence=confidence,
        summary=summary,
        signals=signals,
        evidence=evidence,
        warnings=warnings,
    )


async def verify_url(url: str, settings: Settings) -> VerifyResponse:
    host = urlparse(url).hostname
    input_type = InputType.social if host and is_social_url(host) else InputType.url
    content = await fetch_url(url, settings)
    if input_type == InputType.social and not content.text:
        content.warnings.append(
            "Social platforms often block automated fetching; "
            "results may rely on the URL/domain only."
        )
    return await _build_response(input_type, content, host, settings)


async def verify_text(text: str, settings: Settings) -> VerifyResponse:
    content = ExtractedContent(text=text)
    return await _build_response(InputType.text, content, None, settings)


async def verify_image(content: ExtractedContent, settings: Settings) -> VerifyResponse:
    return await _build_response(InputType.image, content, None, settings)
