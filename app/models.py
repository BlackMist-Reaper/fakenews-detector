"""Pydantic request/response models for the verification API."""

from enum import Enum

from pydantic import BaseModel, Field, HttpUrl, model_validator


class InputType(str, Enum):
    url = "url"
    text = "text"
    social = "social"
    image = "image"


class Verdict(str, Enum):
    """High-level credibility verdict derived from the aggregate score."""

    likely_credible = "likely_credible"
    uncertain = "uncertain"
    likely_false = "likely_false"


class VerifyRequest(BaseModel):
    """Unified verification request.

    Exactly one of ``url``, ``text`` or ``social_url`` must be provided. Images
    are submitted via the separate multipart ``/verify/image`` endpoint.
    """

    type: InputType
    url: HttpUrl | None = None
    text: str | None = Field(default=None, max_length=20000)
    social_url: HttpUrl | None = None

    @model_validator(mode="after")
    def _check_payload(self) -> "VerifyRequest":
        provided = {
            InputType.url: self.url,
            InputType.text: self.text,
            InputType.social: self.social_url,
        }
        value = provided.get(self.type)
        if self.type == InputType.image:
            raise ValueError("Use the /verify/image endpoint for image inputs.")
        if not value:
            field = {
                InputType.url: "url",
                InputType.text: "text",
                InputType.social: "social_url",
            }[self.type]
            raise ValueError(f"'{field}' is required when type is '{self.type.value}'.")
        return self


class Evidence(BaseModel):
    """A single supporting or contradicting piece of evidence."""

    source: str
    title: str | None = None
    url: str | None = None
    rating: str | None = None
    snippet: str | None = None


class Signal(BaseModel):
    """A named analysis signal contributing to the overall score.

    ``score`` is 0-100 where higher means more credible; ``weight`` is the
    relative importance used when aggregating signals.
    """

    name: str
    score: float = Field(ge=0, le=100)
    weight: float = Field(gt=0)
    detail: str


class VerifyResponse(BaseModel):
    input_type: InputType
    analyzed_text: str | None = None
    source_domain: str | None = None
    credibility_score: float = Field(ge=0, le=100)
    verdict: Verdict
    confidence: float = Field(ge=0, le=1)
    summary: str
    signals: list[Signal]
    evidence: list[Evidence]
    warnings: list[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    llm_enabled: bool
    factcheck_enabled: bool
    ocr_available: bool
