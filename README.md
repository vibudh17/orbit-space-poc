# Orbit POC: QMR-KWT-2 live on a 3D globe

Step 1 of the demo: the satellite moving in real time on a Cesium globe, its ground track
(past 45 min dashed, next 90 min glowing), live lat/lon/altitude/speed, and the next 3 passes
over Dubai and Kuwait City in Dubai time.

```
backend/    Python FastAPI  -> /api/tle (TLE + age), /api/passes (Skyfield)
frontend/   React + Vite + CesiumJS + satellite.js
```

## Step 2: photo gallery
Photos are listed in `backend/photos/photos.json` (instructions inside). Each photo is placed where the
satellite was at capture time, with its ground footprint drawn on the globe.
- Sample photos (now): the backend finds the satellite's closest recent pass over a city and uses Esri imagery of that spot.
- Real photos (later): drop the image into `backend/photos/` and add `file` + `captured_at` (UTC) to the JSON.

## Step 3: AI labels + captions
Opening a photo sends it to a vision model, which returns labels (desert, coast, city, clouds...)
and a one-line caption in English and Arabic. Results are cached in `backend/photos/ai_cache.json`.
- Default: Google Gemini free tier. Get a key at https://aistudio.google.com/apikey
- Copy `backend/.env.example` to `backend/.env`, set `GEMINI_API_KEY`, restart `npm run dev`.
- Switch to Claude: `AI_PROVIDER=claude` + `ANTHROPIC_API_KEY` in `.env`.
- No key: everything else works, the card says "AI is off". Delete `ai_cache.json` to re-run the AI.
- For hosting: open every photo once locally, then commit `ai_cache.json` so the online demo needs no AI calls.

## Run it (one command, Git Bash)

Needs Python 3.10+ and Node 20.19+ (or 22.12+).

```bash
npm run setup   # once: root tools, Python venv + backend packages, frontend packages
npm run dev     # every time: starts backend (:8000) and frontend (:5173) together
```
Open http://localhost:5173. Ctrl+C stops both.
Logs are prefixed `[api]` (Python) and `[web]` (Vite).

Check http://127.0.0.1:8000/api/tle shows `"source": "celestrak"`.
API docs: http://127.0.0.1:8000/docs

Run only one side: `npm run dev:api` or `npm run dev:web`.

## Before a demo
- Open `/api/tle?refresh=true` to pull a fresh TLE, and check the panel footer says the epoch is under ~3 days old.
- Compare lat/lon with https://www.n2yo.com/?s=67291 at the same moment.
- `backend/tle.txt` in the repo is a sample orbit. After the first successful CelesTrak fetch it is overwritten with the real one, which is then the offline fallback.


## Deploy to Vercel (free Hobby plan)

Vercel builds the React app into static files (`frontend/dist`) and runs the FastAPI backend as one
Python serverless function (`api/index.py` loads `backend/main.py`). `vercel.json` sends `/api/...` to it.

1. `npm run prepare-demo` (fresh TLE, freeze sample photo times, generate all captions). Vercel can't
   save files, so these results must be committed.
2. Push to a GitHub repo.
3. https://vercel.com/new -> import the repo -> Deploy (settings come from `vercel.json`).
   Optional env var: `GEMINI_API_KEY` (only for photos without a cached caption).
4. Every push to `main` redeploys.

Free plan: functions up to 300 s (we use 60 s), 500 MB Python bundle, no file saving on the server,
a few seconds of cold start, non-commercial use only.
