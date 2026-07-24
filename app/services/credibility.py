"""Heuristic source-credibility scoring based on the publishing domain.

This is intentionally transparent and dependency-free so the service returns a
useful signal even without any external API keys. The lists below are seeds, not
an authoritative ranking; they should be extended over time or replaced by a
dedicated reputation provider.
"""

from dataclasses import dataclass

import tldextract

# Well-established outlets and reference sources with editorial standards.
HIGH_TRUST_DOMAINS: set[str] = {
    "reuters.com",
    "apnews.com",
    "bbc.com",
    "bbc.co.uk",
    "npr.org",
    "nature.com",
    "science.org",
    "nih.gov",
    "who.int",
    "nasa.gov",
    "cdc.gov",
    "economist.com",
    "ft.com",
    "wsj.com",
    "nytimes.com",
    "washingtonpost.com",
    "theguardian.com",
    "propublica.org",
    "pbs.org",
}

# Dedicated fact-checking organisations.
FACT_CHECK_DOMAINS: set[str] = {
    "snopes.com",
    "politifact.com",
    "factcheck.org",
    "fullfact.org",
    "apnews.com",
    "reuters.com",
    "afp.com",
}

# Domains repeatedly flagged for fabricated or misleading content.
LOW_TRUST_DOMAINS: set[str] = {
    "theonion.com",
    "empirenews.net",
    "worldnewsdailyreport.com",
    "nationalreport.net",
    "beforeitsnews.com",
    "yournewswire.com",
    "naturalnews.com",
    "infowars.com",
}

# TLDs disproportionately associated with spam / low-quality content.
SUSPICIOUS_TLDS: set[str] = {"xyz", "top", "click", "info", "buzz", "tk", "ml", "ga", "cf"}


@dataclass
class DomainAssessment:
    domain: str | None
    score: float  # 0-100, higher = more credible
    detail: str


def registered_domain(url_or_host: str) -> str | None:
    """Return the registrable domain (e.g. ``bbc.co.uk``) or ``None``."""
    if not url_or_host:
        return None
    extracted = tldextract.extract(url_or_host)
    if not extracted.domain or not extracted.suffix:
        return None
    return f"{extracted.domain}.{extracted.suffix}".lower()


def assess_domain(url_or_host: str | None) -> DomainAssessment:
    """Score a domain's baseline credibility from curated seed lists."""
    if not url_or_host:
        return DomainAssessment(None, 50.0, "No source domain available; using neutral baseline.")

    domain = registered_domain(url_or_host)
    if domain is None:
        return DomainAssessment(None, 45.0, "Could not parse a valid domain from the input.")

    extracted = tldextract.extract(url_or_host)
    tld = extracted.suffix.split(".")[-1]

    if domain in LOW_TRUST_DOMAINS:
        return DomainAssessment(
            domain, 12.0, f"'{domain}' is a known satire or fabricated-news source."
        )
    if domain in HIGH_TRUST_DOMAINS:
        return DomainAssessment(
            domain, 88.0, f"'{domain}' is an established outlet with editorial standards."
        )
    if tld in {"gov", "edu"} or domain.endswith((".gov", ".edu")):
        return DomainAssessment(
            domain, 85.0, f"'{domain}' is a government or educational institution."
        )

    score = 50.0
    reasons = [f"'{domain}' is not in the curated trust lists; using neutral baseline."]
    if tld in SUSPICIOUS_TLDS:
        score -= 12.0
        reasons.append(f"TLD '.{tld}' is frequently associated with low-quality sites.")
    return DomainAssessment(domain, max(0.0, min(100.0, score)), " ".join(reasons))


def is_fact_checker(url_or_host: str | None) -> bool:
    domain = registered_domain(url_or_host or "")
    return domain in FACT_CHECK_DOMAINS if domain else False
