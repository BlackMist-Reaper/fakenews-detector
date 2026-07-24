import httpx
import pytest
import respx

from app.config import Settings
from app.services.extraction import fetch_url, is_social_url


def test_is_social_url():
    assert is_social_url("x.com")
    assert is_social_url("www.twitter.com")
    assert is_social_url("m.facebook.com")
    assert not is_social_url("reuters.com")


@respx.mock
@pytest.mark.asyncio
async def test_fetch_url_extracts_text():
    html = "<html><head><title>Hello</title></head><body><p>Real news here.</p></body></html>"
    respx.get("https://example.com/a").mock(
        return_value=httpx.Response(200, html=html, headers={"content-type": "text/html"})
    )
    content = await fetch_url("https://example.com/a", Settings())
    assert content.title == "Hello"
    assert "Real news here." in content.text
    assert not content.warnings


@respx.mock
@pytest.mark.asyncio
async def test_fetch_url_http_error():
    respx.get("https://example.com/missing").mock(return_value=httpx.Response(404))
    content = await fetch_url("https://example.com/missing", Settings())
    assert content.warnings
    assert "404" in content.warnings[0]


@respx.mock
@pytest.mark.asyncio
async def test_fetch_url_non_html():
    respx.get("https://example.com/data.json").mock(
        return_value=httpx.Response(
            200, json={"a": 1}, headers={"content-type": "application/json"}
        )
    )
    content = await fetch_url("https://example.com/data.json", Settings())
    assert any("Unsupported content type" in w for w in content.warnings)
