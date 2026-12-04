"""
Predicts when QMR-KWT-2 will pass over a city.

A "pass" = the satellite rises above the horizon, climbs to its highest point,
then sets. For a low satellite (~500 km up) a pass lasts only ~5-10 minutes,
and a given city sees a few passes per day.

We use Skyfield, which runs the same SGP4 math as satellite.js in the browser,
and has a ready-made `find_events` function that searches for rise / peak / set.

"Elevation" is the angle above the horizon: 0 deg = on the horizon, 90 deg =
straight overhead. Below ~10 deg buildings and hills usually block the view
(and the radio signal), so by default we only count passes that reach 10 deg.
"""
from datetime import timedelta
from zoneinfo import ZoneInfo

from skyfield.api import EarthSatellite, load, wgs84

from radio import radio_plan

DUBAI_TZ = ZoneInfo("Asia/Dubai")  # UTC+4, no daylight saving

CITIES = {
    "Dubai": (25.2048, 55.2708),
    "Kuwait City": (29.3759, 47.9774),
}

# Skyfield's timescale knows about leap seconds etc. (uses built-in data, no download).
ts = load.timescale()


def next_passes(line1: str, line2: str, name: str, lat: float, lon: float,
                count: int = 3, min_elevation: float = 10.0, search_days: int = 4) -> list[dict]:
    sat = EarthSatellite(line1, line2, name, ts)
    observer = wgs84.latlon(lat, lon)  # a point on the ground (WGS84 = GPS ellipsoid)

    t0 = ts.now()
    t1 = ts.from_datetime(t0.utc_datetime() + timedelta(days=search_days))

    # events: 0 = rise above min_elevation, 1 = highest point, 2 = set below it
    times, events = sat.find_events(observer, t0, t1, altitude_degrees=min_elevation)

    passes, current = [], {}
    for t, ev in zip(times, events):
        if ev == 0:                       # a new pass starts
            current = {"rise": t}
        elif ev == 1 and "rise" in current:
            # (sat - observer).at(t) = the vector from the city to the satellite.
            # .altaz() turns it into elevation (alt) and compass direction (az).
            alt, az, distance = (sat - observer).at(t).altaz()
            current["peak"] = t
            current["max_elevation_deg"] = round(alt.degrees, 1)
        elif ev == 2 and "peak" in current:  # pass finished: save it
            current["set"] = t
            item = _to_json(current)
            # Ham radio helper: pointing + Doppler-corrected frequencies (see radio.py)
            item["radio"] = radio_plan(sat, observer, ts, current["rise"], current["peak"], t)
            passes.append(item)
            current = {}
            if len(passes) == count:
                break
        # If we start in the middle of a pass, the first events are 1 or 2
        # without a 0 before them; the "in current" checks skip that half pass.
    return passes


def _to_json(p: dict) -> dict:
    def dubai(t):
        return t.utc_datetime().astimezone(DUBAI_TZ).isoformat(timespec="seconds")
    seconds = (p["set"].utc_datetime() - p["rise"].utc_datetime()).total_seconds()
    return {
        "rise": dubai(p["rise"]),
        "peak": dubai(p["peak"]),
        "set": dubai(p["set"]),
        "max_elevation_deg": p["max_elevation_deg"],
        "duration_min": round(seconds / 60, 1),
    }
