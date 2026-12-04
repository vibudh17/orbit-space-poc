"""
Small API for the Orbit POC.

  GET /api/tle      -> the current TLE + where it came from + how old it is
  GET /api/passes   -> next passes over Dubai and Kuwait City (Dubai time)
  GET /api/photos   -> photos with where/when they were taken (step 2)
  /api/photo-files/ -> the image files in backend/photos/
  GET /api/photo-image/{id} -> the stand-in picture of a sample photo (checked + CDN-cached)
  GET /api/health   -> decoded telemetry: battery, solar, temperatures (health panel)
  GET /api/ai/status        -> is the AI switched on (API key present)?
  POST /api/photos/{id}/ai  -> label + caption one photo with AI (step 3)

Run:  uvicorn main:app --reload --port 8000
Docs: http://127.0.0.1:8000/docs  (FastAPI builds this page for you)
"""
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.staticfiles import StaticFiles

from passes import CITIES, next_passes
from ai import KEY_NAMES, PROVIDER, ai_enabled, ai_model, analyze
from health import get_health
from photos import PHOTOS_DIR, list_photos, sample_image_bytes
from tle_service import NORAD_ID, get_tle, tle_epoch

app = FastAPI(title="Orbit POC API")

# Serve the real photo files (jpg/png you drop into backend/photos/).
app.mount("/api/photo-files", StaticFiles(directory=PHOTOS_DIR), name="photo-files")


@app.get("/api/tle")
def tle(refresh: bool = False):
    t = get_tle(force_refresh=refresh)
    epoch = tle_epoch(t["line1"])
    age_days = (datetime.now(timezone.utc) - epoch).total_seconds() / 86400
    return {
        "norad_id": NORAD_ID,
        "name": t["name"],
        "line1": t["line1"],
        "line2": t["line2"],
        "source": t["source"],          # celestrak | cache | fallback
        "epoch": epoch.isoformat(),
        "age_days": round(age_days, 2),  # older than ~3 days = position less accurate
    }


@app.get("/api/passes")
def passes(count: int = Query(3, ge=1, le=10),
           min_elevation: float = Query(10.0, ge=0, le=60)):
    t = get_tle()
    return {
        "timezone": "Asia/Dubai",
        "min_elevation_deg": min_elevation,
        "cities": [
            {
                "name": city,
                "lat": lat,
                "lon": lon,
                "passes": next_passes(t["line1"], t["line2"], t["name"], lat, lon,
                                      count=count, min_elevation=min_elevation),
            }
            for city, (lat, lon) in CITIES.items()
        ],
    }


@app.get("/api/photos")
def photos():
    return {"timezone": "Asia/Dubai", "photos": list_photos(get_tle())}


@app.get("/api/ai/status")
def ai_status():
    return {"enabled": ai_enabled(), "provider": PROVIDER, "model": ai_model()}


@app.post("/api/photos/{photo_id}/ai")
def photo_ai(photo_id: str):
    photo = next((p for p in list_photos(get_tle()) if p["id"] == photo_id), None)
    if photo is None:
        raise HTTPException(404, "No such photo")
    if not ai_enabled():
        raise HTTPException(503, f"AI is off: add {KEY_NAMES.get(PROVIDER, 'an API key')} to backend/.env and restart")
    try:
        r = analyze(photo, PHOTOS_DIR)
    except Exception as exc:  # network, bad key, image download failed...
        raise HTTPException(502, f"AI request failed: {exc}")
    return {"labels": r["labels"], "caption_en": r["caption_en"], "caption_ar": r["caption_ar"]}


@app.get("/api/photo-image/{photo_id}")
def photo_image(photo_id: str):
    photo = next((p for p in list_photos(get_tle()) if p["id"] == photo_id and p["sample"]), None)
    if photo is None:
        raise HTTPException(404, "No such sample photo")
    try:
        data, media = sample_image_bytes(photo)
    except RuntimeError as exc:
        raise HTTPException(502, str(exc))
    # Browsers keep it 1 day; Vercel's CDN keeps it 7 days, so Esri is asked only once a week.
    return Response(data, media_type=media,
                    headers={"Cache-Control": "public, max-age=86400, s-maxage=604800"})


@app.get("/api/health")
def health():
    try:
        return get_health()
    except ImportError:
        # The decoder library isn't installed yet: tell the user how to fix it.
        raise HTTPException(503, "Telemetry decoder missing. Run: node scripts/py.mjs -m pip install -r requirements.txt")
