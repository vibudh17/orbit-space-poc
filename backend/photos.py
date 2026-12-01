"""
Photo gallery: puts every photo on the map where the satellite was when it took it.

The key idea
  A camera on a satellite points straight down (at "nadir"). So the centre of the
  photo is simply the point on Earth directly under the satellite at capture time.
  We already know how to get that: run SGP4 for that exact time (same as the live dot).

  Photo footprint (the area the picture covers):
      width on the ground = 2 x altitude x tan(field_of_view / 2)
  e.g. 500 km up with a 20 deg lens -> 2 x 500 x tan(10 deg) = ~176 km across.
  (20 deg is a guess for QMR-KWT-2's camera; change CAMERA_FOV_DEG when we know.)

Photos are listed in photos/photos.json (see the "_help" notes inside it).
Step 3 will fill each photo's labels / caption_en / caption_ar with AI.
"""
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from skyfield.api import EarthSatellite, wgs84

from ai import cached_result
from passes import ts

PHOTOS_DIR = Path(__file__).parent / "photos"
MANIFEST = PHOTOS_DIR / "photos.json"
CAMERA_FOV_DEG = 20.0
DUBAI_TZ = ZoneInfo("Asia/Dubai")
KM_PER_DEG_LAT = 111.32  # one degree of latitude is ~111 km everywhere

# Places the sample photos are "taken" over.
SAMPLE_TARGETS = {
    "Dubai": (25.2048, 55.2708),
    "Kuwait City": (29.3759, 47.9774),
    "Doha": (25.2854, 51.5310),
    "Muscat": (23.5880, 58.3829),
    "Riyadh": (24.7136, 46.6753),
    "Cairo": (30.0444, 31.2357),
}

_cache: dict = {}  # {"key": (tle line1, manifest mtime, 10-min bucket), "data": [...]}


def nadir_point(sat: EarthSatellite, when_utc: datetime) -> dict:
    """Lat/lon/altitude of the point directly under the satellite at `when_utc`."""
    t = ts.from_datetime(when_utc)
    geo = wgs84.geographic_position_of(sat.at(t))  # SGP4 + Earth rotation, done for us
    return {
        "lat": round(geo.latitude.degrees, 4),
        "lon": round(geo.longitude.degrees, 4),
        "alt_km": round(geo.elevation.km, 1),
    }


def footprint(lat: float, lon: float, alt_km: float) -> dict:
    """The box on the ground the photo covers, as west/south/east/north degrees."""
    half_km = alt_km * math.tan(math.radians(CAMERA_FOV_DEG / 2))
    dlat = half_km / KM_PER_DEG_LAT
    # A degree of longitude gets shorter towards the poles (cos of latitude).
    dlon = half_km / (KM_PER_DEG_LAT * math.cos(math.radians(lat)))
    return {"west": round(lon - dlon, 4), "south": round(lat - dlat, 4),
            "east": round(lon + dlon, 4), "north": round(lat + dlat, 4),
            "width_km": round(2 * half_km)}


def last_overflight(sat: EarthSatellite, lat: float, lon: float, days_back: int = 7) -> datetime | None:
    """
    For SAMPLE photos: the most recent time the satellite went (almost) over a place.
    We look for passes in the last few days and keep the one with the highest
    elevation: 90 deg would be exactly overhead, so higher = closer to the city.
    """
    place = wgs84.latlon(lat, lon)
    now = ts.now()
    start = ts.from_datetime(now.utc_datetime() - timedelta(days=days_back))
    times, events = sat.find_events(place, start, now, altitude_degrees=30.0)
    best, best_alt = None, -1.0
    for t, ev in zip(times, events):
        if ev == 1:  # 1 = highest point of a pass
            alt = (sat - place).at(t).altaz()[0].degrees
            if alt > best_alt:
                best, best_alt = t, alt
    return best.utc_datetime() if best is not None else None


def esri_image_url(fp: dict, size: int = 512) -> str:
    """A stand-in 'photo': Esri satellite imagery cut to the footprint box."""
    bbox = f"{fp['west']},{fp['south']},{fp['east']},{fp['north']}"
    return ("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export"
            f"?bbox={bbox}&bboxSR=4326&imageSR=3857&size={size},{size}&format=jpg&f=image")


def list_photos(tle: dict) -> list[dict]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    bucket = int(datetime.now(timezone.utc).timestamp() // 600)
    key = (tle["line1"], MANIFEST.stat().st_mtime, bucket)
    if _cache.get("key") == key:
        return _cache["data"]

    sat = EarthSatellite(tle["line1"], tle["line2"], tle["name"], ts)
    out = []
    for p in manifest["photos"]:
        if p.get("captured_at"):                       # real photo
            when = datetime.fromisoformat(p["captured_at"].replace("Z", "+00:00"))
        elif p.get("sample_target") in SAMPLE_TARGETS:  # sample photo
            when = last_overflight(sat, *SAMPLE_TARGETS[p["sample_target"]])
            if when is None:
                continue  # no close pass in the window; skip this sample
        else:
            continue

        pos = nadir_point(sat, when)
        fp = footprint(pos["lat"], pos["lon"], pos["alt_km"])
        is_sample = not p.get("file")
        out.append({
            "id": p["id"],
            "title": p.get("title", p["id"]),
            "sample": is_sample,
            "image_url": esri_image_url(fp) if is_sample else f"/api/photo-files/{p['file']}",
            "captured_at": when.astimezone(DUBAI_TZ).isoformat(timespec="seconds"),
            **pos,
            "footprint": fp,
            # Filled by step 3 (AI): see ai.py. Merged in below from the AI cache.
            "labels": p.get("labels", []),
            "caption_en": p.get("caption_en"),
            "caption_ar": p.get("caption_ar"),
        })
        cached = cached_result(out[-1])
        if cached:
            out[-1].update(labels=cached["labels"], caption_en=cached["caption_en"],
                           caption_ar=cached["caption_ar"])

    out.sort(key=lambda x: x["captured_at"], reverse=True)  # newest first
    _cache.update(key=key, data=out)
    return out
