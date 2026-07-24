# Fake News Verifier

A backend API that assesses the credibility of information circulating online. Submit a
**URL**, a **free-text claim**, a **social-media post URL**, or an **image**, and the service
returns a credibility score (0–100), a verdict, a confidence level, an explanation, and cited
evidence.

The service is built around **pluggable providers that degrade gracefully**: it produces a
useful result out of the box using source-reputation and linguistic heuristics, and gets
substantially stronger when you add optional API keys for published fact-checks and LLM
reasoning.

## How it works

Each request is turned into a set of weighted **signals** that are aggregated into a final score:

| Signal | Weight | Requires a key? | What it measures |
| --- | --- | --- | --- |
| `source_credibility` | 1.2 | No | Reputation of the publishing domain (curated seed lists + TLD heuristics) |
| `language_heuristics` | 0.8 | No | Sensationalism, clickbait punctuation, excessive capitalisation |
| `fact_check_matches` | 2.0 | Google Fact Check API | Published fact-checks matching the claim |
| `llm_analysis` | 1.6 | OpenAI/Anthropic | Claim-level factual reasoning + red flags |

`credibility_score` is the weighted mean of the available signals. `verdict` is
`likely_credible` (≥65), `uncertain` (41–64), or `likely_false` (≤40). `confidence` grows with
the number of signals and whether external corroboration (fact-check/LLM) was available.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Optional: enable stronger providers
cp .env.example .env   # then edit

uvicorn app.main:app --reload
```

Open the interactive docs at http://localhost:8000/docs.

### OCR (image inputs)

Image verification uses Tesseract. Install the system package to enable it:

```bash
sudo apt-get install -y tesseract-ocr   # Debian/Ubuntu
```

If Tesseract is missing, `/verify/image` still responds but reports OCR as unavailable.

## API

### `GET /health`
Reports which optional providers are active.

### `POST /verify`
Verify a URL, social post URL, or free-text claim.

```bash
# URL
curl -s localhost:8000/verify -H 'content-type: application/json' \
  -d '{"type":"url","url":"https://www.reuters.com/some-article"}'

# Free-text claim
curl -s localhost:8000/verify -H 'content-type: application/json' \
  -d '{"type":"text","text":"SHOCKING: doctors HATE this one miracle cure!!!"}'

# Social post
curl -s localhost:8000/verify -H 'content-type: application/json' \
  -d '{"type":"social","social_url":"https://x.com/user/status/123"}'
```

### `POST /verify/image`
Multipart upload; text is extracted via OCR then analysed.

```bash
curl -s localhost:8000/verify/image -F 'file=@screenshot.png'
```

### Example response

```json
{
  "input_type": "text",
  "analyzed_text": "SHOCKING: doctors HATE this one miracle cure!!!",
  "source_domain": null,
  "credibility_score": 34.2,
  "verdict": "likely_false",
  "confidence": 0.44,
  "summary": "Assessed as likely false (score 34.2/100) from 2 signal(s).",
  "signals": [ ... ],
  "evidence": [ ... ],
  "warnings": [ "LLM analysis is disabled; add an API key for deeper claim-level reasoning." ]
}
```

## Configuration

All settings are environment variables (see `.env.example`). Keys are optional; absent
providers are skipped and noted in the response `warnings`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `LLM_PROVIDER` | `none` | `openai`, `anthropic`, or `none` |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | – / `gpt-4o-mini` | OpenAI credentials |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` | – / `claude-3-5-sonnet-latest` | Anthropic credentials |
| `GOOGLE_FACTCHECK_API_KEY` | – | Google Fact Check Tools API |
| `HTTP_TIMEOUT_SECONDS` | `10` | Outbound request timeout |

## Development

```bash
pip install -r requirements-dev.txt
ruff check .
mypy app
pytest
```

## Limitations & responsible use

- The domain trust lists are small seeds, not an authoritative ranking. Extend them or
  integrate a dedicated reputation provider for production use.
- Heuristic-only mode detects *style* cues, not ground truth. Treat scores as guidance,
  not a definitive fact-check.
- Social platforms frequently block automated fetching, so social results may rely on the
  domain/URL alone.
- This tool assists human judgement; it does not replace it.
