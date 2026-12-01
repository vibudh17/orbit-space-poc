"""
Vercel entry point.

On Vercel, every .py file in /api becomes a serverless function. This one just
loads our normal FastAPI app from backend/main.py, so the same code runs
locally (uvicorn) and online (Vercel). vercel.json sends every /api/... request here,
and FastAPI still sees the original path (/api/tle, /api/photos, ...).
"""
import sys
from pathlib import Path

# Make "from passes import ..." etc. inside backend/ work.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from main import app  # noqa: E402,F401  (Vercel looks for a variable called `app`)
