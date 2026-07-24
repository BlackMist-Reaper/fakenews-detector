import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "llm_enabled" in body
    assert "factcheck_enabled" in body


def test_verify_text_sensational():
    resp = client.post(
        "/verify",
        json={"type": "text", "text": "SHOCKING miracle cure they don't want you to know!!!"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["input_type"] == "text"
    assert body["verdict"] in {"likely_false", "uncertain"}
    assert 0 <= body["credibility_score"] <= 100
    assert any(s["name"] == "language_heuristics" for s in body["signals"])


def test_verify_text_missing_field():
    resp = client.post("/verify", json={"type": "text"})
    assert resp.status_code == 422


def test_verify_image_type_rejected_on_json_endpoint():
    resp = client.post("/verify", json={"type": "image"})
    assert resp.status_code == 422


@respx.mock
def test_verify_url():
    html = (
        "<html><head><title>Budget approved</title></head>"
        "<body><p>The council approved the budget.</p></body></html>"
    )
    respx.get("https://www.reuters.com/article").mock(
        return_value=httpx.Response(200, html=html, headers={"content-type": "text/html"})
    )
    resp = client.post(
        "/verify", json={"type": "url", "url": "https://www.reuters.com/article"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["source_domain"] == "reuters.com"
    assert body["credibility_score"] >= 60
    assert any(s["name"] == "source_credibility" for s in body["signals"])


def test_verify_image_empty_upload():
    resp = client.post("/verify/image", files={"file": ("x.png", b"", "image/png")})
    assert resp.status_code == 422


def test_verify_image_non_image():
    resp = client.post(
        "/verify/image", files={"file": ("x.png", b"not-an-image", "image/png")}
    )
    # OCR unavailable or invalid image -> still returns a response with warnings.
    assert resp.status_code == 200
    body = resp.json()
    assert body["input_type"] == "image"
    assert body["warnings"]


@pytest.mark.parametrize("bad", [{"type": "url"}, {"type": "social"}])
def test_verify_missing_url_fields(bad):
    resp = client.post("/verify", json=bad)
    assert resp.status_code == 422
