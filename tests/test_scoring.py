from app.models import Signal, Verdict
from app.providers.factcheck import rating_to_truthfulness
from app.scoring import aggregate, analyze_text_heuristics, compute_confidence, to_verdict


def test_sensational_text_scored_low():
    signal = analyze_text_heuristics(
        "SHOCKING: doctors HATE this one miracle cure!!! Share this now before it's banned!"
    )
    assert signal.score < 50


def test_neutral_text_scored_higher():
    neutral = analyze_text_heuristics(
        "The city council approved the annual budget after a public consultation period."
    )
    sensational = analyze_text_heuristics("SHOCKING miracle cure they don't want you to know!!!")
    assert neutral.score > sensational.score


def test_empty_text_neutral():
    assert analyze_text_heuristics("   ").score == 50.0


def test_aggregate_weighted_mean():
    signals = [
        Signal(name="a", score=100, weight=1, detail=""),
        Signal(name="b", score=0, weight=1, detail=""),
    ]
    assert aggregate(signals) == 50.0


def test_aggregate_respects_weight():
    signals = [
        Signal(name="a", score=90, weight=3, detail=""),
        Signal(name="b", score=10, weight=1, detail=""),
    ]
    assert aggregate(signals) == 70.0


def test_verdict_thresholds():
    assert to_verdict(80) == Verdict.likely_credible
    assert to_verdict(50) == Verdict.uncertain
    assert to_verdict(20) == Verdict.likely_false


def test_confidence_increases_with_external():
    sigs = [Signal(name="a", score=50, weight=1, detail="")]
    with_external = compute_confidence(sigs, has_external=True)
    without_external = compute_confidence(sigs, has_external=False)
    assert with_external > without_external


def test_rating_to_truthfulness():
    assert rating_to_truthfulness("False") == 0.1
    assert rating_to_truthfulness("Mostly True") == 0.9
    assert rating_to_truthfulness("Half True") == 0.5
    assert rating_to_truthfulness("Unrated blah") is None
    assert rating_to_truthfulness(None) is None
