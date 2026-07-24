from app.services import credibility


def test_high_trust_domain():
    a = credibility.assess_domain("https://www.reuters.com/world/article")
    assert a.domain == "reuters.com"
    assert a.score >= 80


def test_low_trust_domain():
    a = credibility.assess_domain("https://www.theonion.com/some-satire")
    assert a.domain == "theonion.com"
    assert a.score <= 20


def test_gov_domain():
    a = credibility.assess_domain("https://data.cdc.gov/dataset")
    assert a.score >= 80


def test_suspicious_tld_penalty():
    neutral = credibility.assess_domain("https://example.com/x").score
    suspicious = credibility.assess_domain("https://random-blog.xyz/x").score
    assert suspicious < neutral


def test_no_domain_neutral():
    a = credibility.assess_domain(None)
    assert a.domain is None
    assert a.score == 50.0


def test_is_fact_checker():
    assert credibility.is_fact_checker("https://www.snopes.com/fact-check/x")
    assert not credibility.is_fact_checker("https://example.com")
