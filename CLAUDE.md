# Orbital Space POC – project context

## Who I am
- Vibu, full-stack developer, based in Dubai.
- Background in GIS: worked on GeoWGS84 DataStore (satellite imagery marketplace, AOI drawing, image footprints on maps).
- Moving into the AI field; this POC is also a portfolio piece.
- New to orbit calculations: explain orbit-related code simply, with comments.

## The client
- Orbital Space (https://www.orbital-space.com), private aerospace company in Dubai, founded 2018.
- Builds/operates small satellite missions, lunar payloads (Lunaris, with ispace, ~2030), and space-education programs (STEAM bootcamps, CubeSat kits).
- I know people there and plan to show a working demo directly (no proposal deck first).

## The satellite
- QMR-KWT-2, a 1U CubeSat (about 10 cm cube), NORAD ID 67291, launched 28 Dec 2025 on Soyuz.
- Payload: low-resolution Earth camera + amateur-radio FM transponder (downlink 436.950 MHz, uplink 145.920 MHz).
- Education and amateur radio mission; images are not commercial-grade (not like WorldView/GeoEye).
- Public SatNOGS dashboard exists but looks empty (likely signals received but telemetry not decoded into graphs).
- Orbital Space already has a live tracking dashboard on their website, so the value of this POC is the
  map + photo + AI layer, not tracking alone.

## POC plan (build one step at a time)
1. Live map: satellite moving in real time, ground track (past 45 min, next 90 min), side panel
   (lat/lon, altitude, speed), next 3 passes over Dubai (25.2048, 55.2708) and Kuwait City (29.3759, 47.9774)
   in Dubai local time.
2. Photo gallery on the map: each photo placed where the satellite was at the capture time
   (use sample Earth photos until real ones are available).
3. AI: auto-label each photo (desert, coast, clouds, city) and write a one-line caption in Arabic and English.
4. Optional: .NET backend later (3D Cesium globe is now part of step 1).

## Tech choices (updated 1 Dec 2026, replaces the plain HTML + Leaflet plan)
- Frontend: React (Vite, plain JavaScript) in `frontend/`. 3D globe with CesiumJS from step 1.
  satellite.js v6 (SGP4) computes the live position and ground track in the browser.
  Basemap: Esri World Imagery tiles (no Cesium ion token needed).
- Backend: Python FastAPI in `backend/`. Fetches and caches the TLE, computes passes with Skyfield.
- TLE source: https://celestrak.org/NORAD/elements/gp.php?CATNR=67291&FORMAT=TLE
  cached 6 h; on failure falls back to `backend/tle.txt` (overwritten after each successful fetch).
  The tle.txt shipped in the repo is a SAMPLE orbit, not the real one.
- Vibu installs libraries themselves: list exact commands, do not run installs on his machine.
- Refresh the TLE before any demo (it goes stale after a few days).
- Verify the position against a public tracker (N2YO, sat 67291) before showing it.
- Clean, modern dark UI, mobile friendly.
- Step 2 (done 1 Dec 2026): backend/photos.py + photos/photos.json; /api/photos gives capture position, footprint
  (CAMERA_FOV_DEG=20, a guess), sample images = Esri export of the footprint.
- Step 3 (done 1 Dec 2026): backend/ai.py labels + captions (EN/AR). AI_PROVIDER=gemini (default, free tier,
  REST via httpx, GEMINI_API_KEY, GEMINI_MODELS list tried in order with retry+backoff on 503, default gemini-flash-latest then gemini-flash-lite-latest) or claude (ANTHROPIC_API_KEY). Keys in backend/.env,
  cache in photos/ai_cache.json (committed, so a hosted demo needs no AI calls). POST /api/photos/{id}/ai, GET /api/ai/status;
  App.jsx triggers it when a photo is opened.
- Vibu plans to host on Vercel: filesystem is read-only, so ai_cache.json/tle.txt writes are skipped there.
- Vercel (prepared 1 Dec 2026, Vibu deploys): vercel.json (framework vite, build frontend -> frontend/dist,
  rewrite /api/(.*) -> /api/index), api/index.py imports backend/main.py, Python deps in ROOT requirements.txt
  (backend/requirements.txt just includes it). `npm run prepare-demo` (backend/prepare_demo.py): fresh TLE, freeze
  sample capture times in photos.json, pre-generate captions. AI cache keyed by photo id + captured_at.
