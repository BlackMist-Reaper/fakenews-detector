"""Content extraction utilities: fetch/parse URLs and OCR images."""

from dataclasses import dataclass, field

import httpx
from bs4 import BeautifulSoup

from app.config import Settings

SOCIAL_HOSTS = {
    "twitter.com",
    "x.com",
    "facebook.com",
    "instagram.com",
    "tiktok.com",
    "threads.net",
    "t.me",
    "reddit.com",
}


@dataclass
class ExtractedContent:
    title: str | None = None
    text: str = ""
    source_url: str | None = None
    warnings: list[str] = field(default_factory=list)


def _clean_text(soup: BeautifulSoup, limit: int) -> tuple[str | None, str]:
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    title = soup.title.string.strip() if soup.title and soup.title.string else None

    # Prefer article/paragraph text; fall back to the whole document.
    nodes = soup.find_all(["article", "p", "h1", "h2"])
    if nodes:
        text = "\n".join(n.get_text(" ", strip=True) for n in nodes)
    else:
        text = soup.get_text(" ", strip=True)
    text = "\n".join(line for line in (ln.strip() for ln in text.splitlines()) if line)
    return title, text[:limit]


async def fetch_url(url: str, settings: Settings) -> ExtractedContent:
    """Download a URL and extract readable title + body text."""
    headers = {"User-Agent": settings.user_agent}
    result = ExtractedContent(source_url=url)
    try:
        async with httpx.AsyncClient(
            timeout=settings.http_timeout_seconds, follow_redirects=True, headers=headers
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            result.source_url = str(resp.url)
    except httpx.HTTPStatusError as exc:
        result.warnings.append(f"Fetch returned HTTP {exc.response.status_code}.")
        return result
    except httpx.HTTPError as exc:
        result.warnings.append(f"Could not fetch URL: {exc.__class__.__name__}.")
        return result

    content_type = resp.headers.get("content-type", "")
    if "html" not in content_type and "xml" not in content_type:
        result.warnings.append(f"Unsupported content type '{content_type or 'unknown'}'.")
        return result

    soup = BeautifulSoup(resp.text, "html.parser")
    result.title, result.text = _clean_text(soup, settings.max_content_chars)
    if not result.text:
        result.warnings.append("No readable text could be extracted from the page.")
    return result


def is_social_url(host: str) -> bool:
    host = host.lower().removeprefix("www.")
    return any(host == s or host.endswith("." + s) for s in SOCIAL_HOSTS)


def ocr_available() -> bool:
    try:
        import pytesseract  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        return False
    try:
        import shutil

        return shutil.which("tesseract") is not None
    except Exception:
        return False


def ocr_image(data: bytes) -> ExtractedContent:
    """Extract text from image bytes via Tesseract OCR."""
    result = ExtractedContent()
    if not ocr_available():
        result.warnings.append(
            "OCR is unavailable (install the 'tesseract-ocr' system package to enable it)."
        )
        return result
    import io

    import pytesseract
    from PIL import Image, UnidentifiedImageError

    try:
        image = Image.open(io.BytesIO(data))
        result.text = pytesseract.image_to_string(image).strip()
    except UnidentifiedImageError:
        result.warnings.append("Uploaded file is not a recognisable image.")
        return result
    if not result.text:
        result.warnings.append("No text detected in the image.")
    return result
