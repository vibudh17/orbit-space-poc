"""
Gets the TLE (Two-Line Element set) for QMR-KWT-2.

What is a TLE?
  Two lines of numbers published by NORAD / CelesTrak that describe a satellite's
  orbit at one moment in time (the "epoch"): how tilted the orbit is (inclination),
  how round it is (eccentricity), how many laps per day it does (mean motion), etc.
  A propagator called SGP4 takes a TLE plus "a time" and returns "where the
  satellite is". TLEs drift out of date, so we refresh them every few hours.

Order we try, best first:
  1. In-memory copy, if still fresh                    -> source "cache"
  2. tle.txt, if it holds a real TLE downloaded less
     than FILE_FRESH_HOURS ago (time stored inside it) -> source "file"
  3. Fresh download: CelesTrak, then SatNOGS as backup -> source "celestrak" / "satnogs"
     (saved to tle.txt with the download time, so restarts don't download again)
  4. The local tle.txt file, however old              -> source "fallback"

Why the care: CelesTrak only publishes a new TLE every few hours and answers
"403 Forbidden" if the same client downloads unchanged data again too soon.
Every restart of the dev server (and every Vercel cold start) used to download,
which is what triggered the 403.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

NORAD_ID = 67291
SAT_NAME = "QMR-KWT-2"  # shown in the UI; databases sometimes still use a launch code like "OBJECT AV"
SOURCES = [
    ("celestrak", f"https://celestrak.org/NORAD/elements/gp.php?CATNR={NORAD_ID}&FORMAT=TLE"),
    ("satnogs", f"https://db.satnogs.org/api/tle/?norad_cat_id={NORAD_ID}&format=json"),
]
HEADERS = {"User-Agent": "orbit-poc/0.1 (satellite demo; low-volume)"}
TLE_FILE = Path(__file__).parent / "tle.txt"
FILE_FRESH_HOURS = 4   # a downloaded tle.txt younger than this is used as-is (no download)
CACHE_HOURS = 6        # keep a downloaded TLE in memory this long
RETRY_MINUTES = 30     # after a failed download, wait this long before trying again
FETCHED_PREFIX = "# fetched "  # 4th line of tle.txt, e.g. "# fetched 2026-12-01T11:50:00Z"

_cache: dict | None = None  # {"name", "line1", "line2", "source", "fetched_at", "expires_at"}


def _parse(text: str) -> tuple[str, str, str]:
    """Turn the raw 3-line text (name, line 1, line 2) into a tuple."""
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if len(lines) < 3 or not lines[1].startswith("1 ") or not lines[2].startswith("2 "):
        raise ValueError(f"Not a valid TLE: {text[:120]!r}")
    # Columns 3-7 of both lines hold the NORAD catalogue number. Make sure it's OUR satellite.
    if lines[1][2:7].strip() != str(NORAD_ID) or lines[2][2:7].strip() != str(NORAD_ID):
        raise ValueError(f"TLE is for NORAD {lines[1][2:7]}, not {NORAD_ID}")
    return lines[0], lines[1], lines[2]


def tle_epoch(line1: str) -> datetime:
    """
    The epoch (the moment the TLE describes) is stored in line 1, columns 19-32,
    as YYDDD.DDDDDDDD: 2-digit year + day of the year with a fraction.
    Example: 25365.5 = year 2025, day 365, half a day in = 31 Dec 2025 12:00 UTC.
    """
    field = line1[18:32]
    yy = int(field[:2])
    year = 2000 + yy if yy < 57 else 1900 + yy  # NORAD's rule for 2-digit years
    day_of_year = float(field[2:])
    return datetime(year, 1, 1, tzinfo=timezone.utc) + timedelta(days=day_of_year - 1)


def _download() -> tuple[str, str, str, str]:
    """Try each source in turn. Returns (name, line1, line2, source)."""
    errors = []
    for source, url in SOURCES:
        try:
            resp = httpx.get(url, timeout=10, headers=HEADERS, follow_redirects=True)
            if resp.status_code == 403 and source == "celestrak":
                errors.append("celestrak: 403 (no newer TLE yet, or downloaded too often)")
                continue
            resp.raise_for_status()
            if source == "satnogs":  # JSON list: [{"tle0": name, "tle1": ..., "tle2": ...}]
                item = resp.json()[0]
                name = item["tle0"].removeprefix("0 ")  # SatNOGS writes names as "0 NAME"
                text = f"{name}\n{item['tle1']}\n{item['tle2']}"
            else:
                text = resp.text
            return (*_parse(text), source)
        except Exception as exc:
            errors.append(f"{source}: {exc}")
    raise RuntimeError("; ".join(errors))


def _read_file() -> tuple[str, str, str, datetime | None]:
    """tle.txt -> (name, line1, line2, when it was downloaded or None)."""
    text = TLE_FILE.read_text(encoding="utf-8")
    name, l1, l2 = _parse("\n".join(ln for ln in text.splitlines() if not ln.startswith("#")))
    fetched = None
    for ln in text.splitlines():
        if ln.startswith(FETCHED_PREFIX):
            fetched = datetime.fromisoformat(ln[len(FETCHED_PREFIX):].strip().replace("Z", "+00:00"))
    return name, l1, l2, fetched


def get_tle(force_refresh: bool = False) -> dict:
    global _cache
    now = datetime.now(timezone.utc)

    def remember(name, l1, l2, source, hours=0.0, minutes=0.0):
        global _cache
        # Fixed display name (keep the SAMPLE warning of the shipped placeholder file).
        name = name if "SAMPLE" in name else SAT_NAME
        _cache = {"name": name, "line1": l1, "line2": l2, "source": source,
                  "fetched_at": now, "expires_at": now + timedelta(hours=hours, minutes=minutes)}
        return _cache

    # 1. Fresh copy in memory?
    if _cache and not force_refresh and now < _cache["expires_at"]:
        return {**_cache, "source": "cache"} if _cache["source"] in ("celestrak", "satnogs") else _cache

    # 2. Recently downloaded tle.txt? Use it, don't bother the servers.
    #    (Even with force_refresh: CelesTrak would just answer 403 this soon.)
    name, l1, l2, fetched = _read_file()
    if fetched and now - fetched < timedelta(hours=FILE_FRESH_HOURS):
        left = timedelta(hours=FILE_FRESH_HOURS) - (now - fetched)
        return remember(name, l1, l2, "file", hours=left.total_seconds() / 3600)

    # 3. Download.
    try:
        name, l1, l2, source = _download()
        try:
            TLE_FILE.write_text(f"{SAT_NAME}\n{l1}\n{l2}\n{FETCHED_PREFIX}{now:%Y-%m-%dT%H:%M:%SZ}\n",
                                encoding="utf-8")
        except OSError:
            pass  # read-only disk (e.g. Vercel): keep it in memory only
        return remember(name, l1, l2, source, hours=CACHE_HOURS)
    except Exception as exc:  # offline, blocked, servers down...
        print(f"[tle] download failed, using {TLE_FILE.name}: {exc}")

    # 4. Last resort: whatever is in tle.txt.
    return remember(name, l1, l2, "fallback", minutes=RETRY_MINUTES)
