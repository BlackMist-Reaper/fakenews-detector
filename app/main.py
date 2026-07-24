"""FastAPI application exposing the verification endpoints."""

from urllib.parse import urlparse

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile

from app import verifier
from app.config import Settings, get_settings
from app.models import HealthResponse, InputType, VerifyRequest, VerifyResponse
from app.services.extraction import ocr_available, ocr_image

app = FastAPI(
    title="Fake News Verifier API",
    version="0.1.0",
    description=(
        "Assess the credibility of URLs, free-text claims, social posts, and images. "
        "Combines source-reputation heuristics, linguistic analysis, published fact-checks, "
        "and (optionally) LLM reasoning into a single credibility score."
    ),
)

MAX_IMAGE_BYTES = 8 * 1024 * 1024


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {"service": "fake-news-verifier", "docs": "/docs"}


@app.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(
        status="ok",
        llm_enabled=settings.llm_enabled,
        factcheck_enabled=settings.factcheck_enabled,
        ocr_available=ocr_available(),
    )


@app.post("/verify", response_model=VerifyResponse)
async def verify(
    request: VerifyRequest, settings: Settings = Depends(get_settings)
) -> VerifyResponse:
    """Verify a URL, free-text claim, or social-media post URL."""
    if request.type in (InputType.url, InputType.social):
        url = str(request.url or request.social_url)
        if not urlparse(url).scheme.startswith("http"):
            raise HTTPException(status_code=422, detail="Only http(s) URLs are supported.")
        return await verifier.verify_url(url, settings)
    if request.type == InputType.text:
        return await verifier.verify_text(request.text or "", settings)
    raise HTTPException(status_code=422, detail="Unsupported input type.")


@app.post("/verify/image", response_model=VerifyResponse)
async def verify_image_endpoint(
    file: UploadFile = File(...), settings: Settings = Depends(get_settings)
) -> VerifyResponse:
    """Verify text extracted from an uploaded image (via OCR)."""
    data = await file.read()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds the 8 MB limit.")
    if not data:
        raise HTTPException(status_code=422, detail="Empty file upload.")
    extracted = ocr_image(data)
    return await verifier.verify_image(extracted, settings)
