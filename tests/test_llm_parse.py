from app.providers.llm import _parse_response


def test_parse_plain_json():
    raw = '{"credibility_score": 80, "confidence": 0.7, "reasoning": "ok", "red_flags": []}'
    result = _parse_response(raw)
    assert result is not None
    assert result.credibility_score == 80
    assert result.confidence == 0.7


def test_parse_fenced_json():
    raw = (
        '```json\n{"credibility_score": 20, "confidence": 0.9, "reasoning": "bad", '
        '"red_flags": ["no sources", "sensational"]}\n```'
    )
    result = _parse_response(raw)
    assert result is not None
    assert result.credibility_score == 20
    assert result.red_flags == ["no sources", "sensational"]


def test_parse_clamps_out_of_range():
    result = _parse_response('{"credibility_score": 250, "confidence": 5}')
    assert result is not None
    assert result.credibility_score == 100
    assert result.confidence == 1.0


def test_parse_invalid_returns_none():
    assert _parse_response("not json at all") is None
    assert _parse_response('{"confidence": 0.5}') is None
