"""
Ham radio helper: Doppler-corrected frequencies + antenna pointing for one pass.

THE DOPPLER EFFECT (same thing you hear when an ambulance drives past):
  While the satellite flies TOWARDS you its radio signal arrives slightly
  HIGHER in frequency; while it flies AWAY it arrives slightly LOWER.
  At ~7.6 km/s that shift is about +/-10 kHz on 437 MHz, which is bigger than
  the radio channel itself, so a ground station must keep re-tuning.

The only number we need is the "range rate": how fast the distance between
the ground station and the satellite is changing (km/s).
  range_rate < 0  -> distance shrinking -> satellite approaching
  range_rate > 0  -> distance growing   -> satellite moving away

  Downlink (satellite talks, we LISTEN):
      f_listen = f_sat * (1 - range_rate / c)
  Uplink (we TALK, satellite listens): we pre-shift our transmitter the
  opposite way so the satellite hears exactly its own frequency:
      f_transmit = f_sat / (1 - range_rate / c)

  c = speed of light = 299 792.458 km/s.

POINTING: azimuth = compass direction (0 = north, 90 = east, ...),
elevation = angle above the horizon. That is what a rotator or a person
holding a Yagi antenna needs.
"""
from datetime import timedelta
from zoneinfo import ZoneInfo

import numpy as np

DUBAI_TZ = ZoneInfo("Asia/Dubai")
C_KM_S = 299_792.458

# QMR-KWT-2 radio (amateur band, per its IARU coordination)
DOWNLINK_MHZ = 436.950   # UHF: satellite -> ground (telemetry beacon)
UPLINK_MHZ = 145.920     # VHF: ground -> satellite
STEP_SECONDS = 20        # one row in the tuning table every 20 s

COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def compass(az_deg: float) -> str:
    return COMPASS[int((az_deg + 22.5) // 45) % 8]


def _point(t, alt, az, dist, rr) -> dict:
    """One moment of the pass, as JSON."""
    rr = float(rr)
    factor = 1 - rr / C_KM_S
    return {
        "t": t.utc_datetime().astimezone(DUBAI_TZ).isoformat(timespec="seconds"),
        "az": round(float(az), 1),
        "dir": compass(float(az)),
        "el": round(float(alt), 1),
        "range_km": round(float(dist)),
        "range_rate_km_s": round(float(rr), 3),
        "rx_mhz": round(DOWNLINK_MHZ * factor, 6),   # tune your receiver here
        "tx_mhz": round(UPLINK_MHZ / factor, 6),     # tune your transmitter here
        "rx_shift_khz": round(DOWNLINK_MHZ * 1000 * (factor - 1), 2),
    }


def radio_plan(sat, observer, ts, rise, peak, set_) -> dict:
    """Pointing + Doppler for a pass, from rise to set (Skyfield Time objects)."""
    seconds = (set_.utc_datetime() - rise.utc_datetime()).total_seconds()
    offsets = list(np.arange(0, seconds, STEP_SECONDS)) + [seconds]
    start = rise.utc_datetime()
    track_times = ts.from_datetimes([start + timedelta(seconds=float(s)) for s in offsets])

    def sample(times):
        # (sat - observer).at(t) = vector from the ground station to the satellite.
        # Measured in the observer's own frame, it gives elevation, azimuth,
        # distance AND how fast each is changing; we only need the range rate.
        alt, az, dist, _, _, rr = (sat - observer).at(times).frame_latlon_and_rates(observer)
        return alt.degrees, az.degrees, dist.km, rr.km_per_s

    alt, az, dist, rr = sample(track_times)
    track = [_point(t, *v) for t, *v in zip(track_times, alt, az, dist, rr)]

    key = ts.from_datetimes([rise.utc_datetime(), peak.utc_datetime(), set_.utc_datetime()])
    k_alt, k_az, k_dist, k_rr = sample(key)
    aos, tca, los = (_point(t, *v) for t, *v in zip(key, k_alt, k_az, k_dist, k_rr))

    return {
        "downlink_mhz": DOWNLINK_MHZ,
        "uplink_mhz": UPLINK_MHZ,
        "aos": aos,   # Acquisition Of Signal: satellite rises above the minimum elevation
        "tca": tca,   # Time of Closest Approach: highest point, Doppler shift crosses zero
        "los": los,   # Loss Of Signal: satellite sets
        "track": track,
    }
