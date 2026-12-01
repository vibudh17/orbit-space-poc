"""
Run this before deploying:   npm run prepare-demo

Why: on Vercel the server can't save files, so anything that has to be "remembered"
must already be in the code you push. This script:
  1. Makes sure tle.txt holds a recent TLE (downloads one unless it's < 4 h old).
  2. Freezes the sample photos: replaces "find the latest pass over Dubai" with the
     exact capture time found now. Otherwise the samples would move every few hours
     and their captions would no longer match.
  3. Generates the AI labels + captions for every photo into photos/ai_cache.json
     (needs GEMINI_API_KEY in backend/.env). Already captioned photos are skipped.
Then commit tle.txt, photos/photos.json and photos/ai_cache.json.
To pick new sample times later: delete the "captured_at" lines of the sample photos and run it again.
"""
import json
from datetime import datetime, timezone

from ai import ai_enabled, analyze
from photos import MANIFEST, PHOTOS_DIR, list_photos
from tle_service import get_tle

# 1. Fresh TLE
tle = get_tle(force_refresh=True)
print(f"TLE: {tle['source']} ({tle['name']})")
if tle["source"] == "fallback":
    print("  ! Could not download a fresh TLE, using the one in tle.txt (see the [tle] line above).")

# 2. Freeze sample photo times
manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
photos = {p["id"]: p for p in list_photos(tle)}
for entry in manifest["photos"]:
    if entry.get("sample_target") and not entry.get("captured_at") and entry["id"] in photos:
        local = photos[entry["id"]]["captured_at"]  # Dubai time, e.g. 2026-11-30T13:47:01+04:00
        utc = datetime.fromisoformat(local).astimezone(timezone.utc)
        entry["captured_at"] = utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        print(f"Froze {entry['id']}: {entry['captured_at']}")
MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

# 3. Captions
if not ai_enabled():
    print("AI is off (no key in backend/.env): skipping captions.")
else:
    for p in list_photos(tle):
        try:
            r = analyze(p, PHOTOS_DIR)
            print(f"Captioned {p['id']}: {r['caption_en']}")
        except Exception as exc:
            print(f"  ! {p['id']} failed: {exc}  (run the script again later; done ones are skipped)")

print("\nDone. Now commit backend/tle.txt, backend/photos/photos.json and backend/photos/ai_cache.json")
