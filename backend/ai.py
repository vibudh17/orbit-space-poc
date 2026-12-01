"""
Step 3: AI labels + one-line captions in English and Arabic, using a vision model.

Two providers, picked with AI_PROVIDER in backend/.env:
  gemini (default) - Google Gemini, has a free tier. Key: GEMINI_API_KEY
  claude           - Anthropic Claude. Key: ANTHROPIC_API_KEY
Both get the same image + prompt and must answer in the same JSON shape,
so the rest of the app doesn't care which one ran. Adding another provider =
one more _ask_xxx() function + one line in PROVIDERS.

How it works
  1. Download the photo bytes (local file or the sample Esri image).
  2. Send image + short prompt, asking for a fixed JSON shape (structured output):
     {labels: [...], caption_en: "...", caption_ar: "..."}
  3. Save the answer in photos/ai_cache.json, so each photo is analysed once.
     Failed attempts are NOT saved, so opening the photo again simply retries.

No API key? Nothing breaks: ai_enabled() is False and the UI says "AI is off".
"""
import base64
import json
import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")  # puts the API keys from .env into os.environ

PROVIDER = os.getenv("AI_PROVIDER", "gemini").lower()
# Gemini models to try, in order. If the first is overloaded or out of free quota,
# we move on to the next. "-latest" aliases always point to Google's current version.
GEMINI_MODELS = [m.strip() for m in
                 os.getenv("GEMINI_MODELS", "gemini-flash-latest,gemini-flash-lite-latest").split(",") if m.strip()]
RETRIES_PER_MODEL = 2      # extra tries when a model says "busy" (HTTP 503/500)
RETRY_WAIT_SECONDS = 2     # wait 2 s, then 4 s ("exponential backoff")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
CACHE_FILE = Path(__file__).parent / "photos" / "ai_cache.json"

# The only labels the AI may use. A fixed list keeps the UI tidy and lets us filter later.
LABELS = ["desert", "coast", "sea", "clouds", "city", "mountains",
          "farmland", "river", "island", "snow", "night"]

# JSON Schema the answer must follow (Claude format; Gemini's version is in _ask_gemini).
SCHEMA = {
    "type": "object",
    "properties": {
        "labels": {"type": "array", "items": {"type": "string", "enum": LABELS}},
        "caption_en": {"type": "string"},
        "caption_ar": {"type": "string"},
    },
    "required": ["labels", "caption_en", "caption_ar"],
    "additionalProperties": False,
}

SYSTEM = (
    "You label Earth-observation photos taken by a small educational CubeSat. "
    "Pick every label from the allowed list that clearly applies (usually 1-4). "
    "Write one short, friendly caption in English (max ~20 words) and the same caption in "
    "Modern Standard Arabic. Only name a place if it is consistent with the coordinates given; "
    "never invent details you cannot see."
)


KEY_NAMES = {"gemini": "GEMINI_API_KEY", "claude": "ANTHROPIC_API_KEY"}


def ai_enabled() -> bool:
    return bool(os.getenv(KEY_NAMES.get(PROVIDER, "")))


def ai_model() -> str:
    return ", ".join(GEMINI_MODELS) if PROVIDER == "gemini" else CLAUDE_MODEL


def _load_cache() -> dict:
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    return {}


def cached_result(photo: dict) -> dict | None:
    """AI result for this exact image, if we already have one."""
    hit = _load_cache().get(photo["id"])
    # Same photo id + same capture moment = same picture. (We don't compare the image URL:
    # a newer TLE can shift a sample photo by a few km, which doesn't change the caption.)
    return hit if hit and hit.get("captured_at") == photo["captured_at"] else None


def _image_bytes(photo: dict, photos_dir: Path) -> tuple[str, str]:
    """Returns (base64 data, media type) for the photo."""
    if photo["image_url"].startswith("/api/photo-files/"):
        path = photos_dir / photo["image_url"].removeprefix("/api/photo-files/")
        data = path.read_bytes()
        media = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    else:
        resp = httpx.get(photo["image_url"], timeout=20)
        resp.raise_for_status()
        data, media = resp.content, resp.headers.get("content-type", "image/jpeg").split(";")[0]
    return base64.standard_b64encode(data).decode("ascii"), media


def _ask_gemini(data: str, media: str, prompt: str) -> tuple[dict, str]:
    """
    Google Gemini, called over plain HTTPS (no extra package needed).
    responseSchema makes Gemini reply with JSON in exactly our shape.
    Gemini's schema format uses upper-case type names (OBJECT, ARRAY, STRING).

    Free models are sometimes busy ("high demand", HTTP 503) or out of daily
    quota (HTTP 429). So for each model in GEMINI_MODELS we:
      - retry a busy model a couple of times, waiting longer each time
      - skip straight to the next model when its quota is used up
    """
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"role": "user", "parts": [
            {"inline_data": {"mime_type": media, "data": data}},
            {"text": prompt},
        ]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "labels": {"type": "ARRAY", "items": {"type": "STRING", "enum": LABELS}},
                    "caption_en": {"type": "STRING"},
                    "caption_ar": {"type": "STRING"},
                },
                "required": ["labels", "caption_en", "caption_ar"],
            },
        },
    }
    headers = {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}
    problems = []

    for model in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in range(RETRIES_PER_MODEL + 1):
            try:
                resp = httpx.post(url, json=body, timeout=60, headers=headers)
            except httpx.TransportError as exc:  # network blip / timeout: treat like "busy"
                problems.append(f"{model}: {exc}")
                time.sleep(RETRY_WAIT_SECONDS * 2 ** attempt)
                continue

            if resp.status_code in (500, 503):          # busy: wait, then try again
                problems.append(f"{model}: busy")
                print(f"[ai] {model} busy, attempt {attempt + 1}")
                if attempt < RETRIES_PER_MODEL:
                    time.sleep(RETRY_WAIT_SECONDS * 2 ** attempt)
                continue
            if resp.status_code in (404, 429):          # model missing / quota used up: next model
                problems.append(f"{model}: {'quota used up' if resp.status_code == 429 else 'not found'}")
                break
            if resp.is_error:  # e.g. "API key not valid": no point trying other models
                raise RuntimeError(resp.json().get("error", {}).get("message", resp.text[:200]))

            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text), model

    raise RuntimeError("All Gemini models are busy or out of free quota right now. "
                       "Try again in a minute. (" + "; ".join(dict.fromkeys(problems)) + ")")


def _ask_claude(data: str, media: str, prompt: str) -> tuple[dict, str]:
    """Anthropic Claude (paid). Same input, same JSON shape out."""
    import anthropic  # only needed when AI_PROVIDER=claude

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    response = client.beta.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=4000,
        system=SYSTEM,
        # effort "low": quick labelling job, no deep reasoning needed (cheaper + faster)
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        # If Claude's safety filter declines, the API retries on a fallback model in the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": media, "data": data}},
            {"type": "text", "text": prompt},
        ]}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("The model declined to describe this image.")
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text), response.model


PROVIDERS = {"gemini": _ask_gemini, "claude": _ask_claude}


def analyze(photo: dict, photos_dir: Path) -> dict:
    """Label + caption one photo with the chosen provider. Cached per photo."""
    hit = cached_result(photo)
    if hit:
        return hit

    data, media = _image_bytes(photo, photos_dir)
    prompt = (f"Captured {photo['captured_at']} (Dubai time) from {photo['alt_km']} km up, "
              f"centre {photo['lat']}, {photo['lon']}, covering about {photo['footprint']['width_km']} km.\n"
              "Label and caption this photo.")
    result, model = PROVIDERS[PROVIDER](data, media, prompt)
    # Keep only allowed labels (belt and braces, in case a provider ignores the enum).
    result["labels"] = [l for l in result.get("labels", []) if l in LABELS]
    result["captured_at"] = photo["captured_at"]
    result["model"] = model

    cache = _load_cache()
    cache[photo["id"]] = result
    try:
        CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass  # read-only disk (e.g. Vercel): still return the answer, just don't cache it
    return result
