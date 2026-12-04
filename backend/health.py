"""
Satellite health: decode QMR-KWT-2 telemetry frames into battery / solar / temperature values.

Background (why the public SatNOGS dashboard is empty)
  QMR-KWT-2 is built on the Sputnix platform. Its telemetry beacon is 9600 baud GMSK
  with Sputnix's own "USP" framing on 436.950 MHz, callsign RS95S. Most SatNOGS ground
  stations can't demodulate USP framing, so very few frames reach the SatNOGS database,
  and the Grafana dashboard has nothing to plot. The frame *decoder* exists though
  (satnogs-decoders, "sputnixusp"), so once frames are captured we can turn them into numbers.

Where frames come from (first one that has data wins)
  1. SatNOGS DB API       - needs a free API token: SATNOGS_DB_TOKEN in backend/.env
  2. telemetry/frames.csv - frames from Orbital Space's own ground station (timestamp,hex)
  3. Simulated frames     - built here in the exact same byte format, so the whole pipeline
                            can be shown. Clearly labelled "simulated" in the UI.

What's inside a frame (AX.25 packet)
  header: destination R2ANF, source RS95S
  payload: one or more blocks, each = packet_type (2 bytes) + 4 bytes + length (2 bytes) + data
    16966 = radio (UHF) beacon:  t_amp, t_uhf (temperatures), uuhf (radio voltage), ...
    60705 = power system:        usb1-3 / isb1-3 (solar panel voltage / current),
                                 uab / iab (battery voltage / current), t1_pw..t4_pw (board temps)
"""
import csv
import math
import os
import random
import struct
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

SATNOGS_SAT_ID = "KXQQ-3629-0199-1434-6296"  # QMR-KWT-2 in the SatNOGS DB
SATNOGS_URL = f"https://db.satnogs.org/api/telemetry/?satellite={SATNOGS_SAT_ID}&format=json"
FRAMES_FILE = Path(__file__).parent / "telemetry" / "frames.csv"
CACHE_MINUTES = 15

# Unit scaling. The decoder gives raw integers; the Sputnix USP convention is millivolts,
# milliamps and degrees C. *** Confirm with Orbital Space before showing numbers as final. ***
MV_TO_V = 1 / 1000
MA_TO_A = 1 / 1000

_cache: dict = {}


# ---------- decoding ----------

def decode_frame(frame: bytes) -> dict | None:
    """Raw bytes -> flat dict of the fields we chart. None if it isn't a telemetry frame."""
    from satnogsdecoders.decoder import Sputnixusp  # the official SatNOGS decoder

    try:
        parsed = Sputnixusp.from_bytes(frame)
    except Exception:
        return None
    out = {}
    for block in parsed.ax25_frame.payload:
        tlm = getattr(block, "tlm", None)
        if block.packet_type == 16966:           # radio beacon
            out.update(t_amp=tlm.t_amp, t_uhf=tlm.t_uhf, uuhf=tlm.uuhf, uptime_s=tlm.uptime_uhf)
        elif block.packet_type in (60705, 56865):  # power system (5 or 4 channels)
            solar_w = sum(u * MV_TO_V * i * MA_TO_A for u, i in
                          ((tlm.usb1, tlm.isb1), (tlm.usb2, tlm.isb2), (tlm.usb3, tlm.isb3)))
            out.update(
                battery_v=round(tlm.uab * MV_TO_V, 3),
                battery_a=round(tlm.iab * MA_TO_A, 3),   # + charging, - discharging
                solar_w=round(solar_w, 2),
                board_temp_c=round((tlm.t1_pw + tlm.t2_pw + tlm.t3_pw + tlm.t4_pw) / 4, 1),
            )
    return out or None


# ---------- frame sources ----------

def _from_satnogs() -> list[tuple[datetime, bytes]]:
    token = os.getenv("SATNOGS_DB_TOKEN")
    if not token:
        return []
    frames, url = [], SATNOGS_URL
    for _ in range(5):  # at most 5 pages; plenty for a demo
        r = httpx.get(url, headers={"Authorization": f"Token {token}"}, timeout=20)
        r.raise_for_status()
        data = r.json()
        items = data.get("results", data) if isinstance(data, dict) else data
        for it in items:
            try:
                ts = datetime.fromisoformat(it["timestamp"].replace("Z", "+00:00"))
                frames.append((ts, bytes.fromhex(it["frame"])))
            except (KeyError, ValueError):
                continue
        url = data.get("next") if isinstance(data, dict) else None
        if not url:
            break
    return frames


def _from_file() -> list[tuple[datetime, bytes]]:
    if not FRAMES_FILE.exists():
        return []
    frames = []
    with FRAMES_FILE.open(encoding="utf-8") as f:
        for row in csv.reader(line for line in f if line.strip() and not line.startswith("#")):
            try:
                frames.append((datetime.fromisoformat(row[0].strip().replace("Z", "+00:00")),
                               bytes.fromhex(row[1].strip())))
            except (IndexError, ValueError):
                continue
    return frames


def _ax25_address(call: str, ssid: int, last: bool) -> bytes:
    """AX.25 stores each callsign letter shifted left by one bit."""
    return bytes(ord(c) << 1 for c in call.ljust(6)) + bytes([0x60 | (ssid << 1) | int(last)])


def _block(packet_type: int, data: bytes) -> bytes:
    return struct.pack("<HHHH", packet_type, 0, 0, len(data)) + data


def simulated_frames(days: float = 3, per_day: int = 14) -> list[tuple[datetime, bytes]]:
    """
    Frames in the REAL byte layout with made-up but realistic values:
    a ~94-minute orbit, about 35 min of it in Earth's shadow (no solar power,
    battery discharging and cooling), the rest in sunlight (charging, warming).
    """
    rng = random.Random(67291)  # fixed seed: same "data" on every request
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    header = _ax25_address("R2ANF", 0, False) + _ax25_address("RS95S", 1, True) + bytes([0x03, 0xF0])
    frames = []
    n = int(days * per_day)
    for k in range(n):
        ts = now - timedelta(days=days) + timedelta(days=days) * (k + rng.random() * 0.6) / n
        phase = (ts.timestamp() / 60 % 94.6) / 94.6          # 0..1 around the orbit
        sun = math.sin(2 * math.pi * phase) > -0.45           # ~37% of the orbit in shadow
        panel_mv = [rng.randint(4600, 5200) if sun else rng.randint(0, 60) for _ in range(3)]
        panel_ma = [rng.randint(60, 170) if sun else 0 for _ in range(3)]
        batt_ma = rng.randint(80, 220) if sun else -rng.randint(110, 180)
        batt_mv = int(7700 + (250 if sun else -150) * (0.5 + 0.5 * math.sin(2 * math.pi * phase))
                      + rng.randint(-25, 25))
        board_c = int(14 + (10 if sun else -6) * abs(math.sin(math.pi * phase)) + rng.randint(-1, 1))
        uhf = struct.pack("<bbBBbbBBIIIHHB", board_c + 3, board_c + 1, 60, 40, 30, 5, 3, 0,
                          int(ts.timestamp()), 86400 * 3 + k * 600, 9600, 120, 7600, 0)
        ps = struct.pack("<HHHHHHhHHHHHhhhhBBBBHIIBB", *panel_mv, *panel_ma, batt_ma,
                         210, 95, 0, 40, 15, board_c, board_c + 1, board_c - 1, board_c,
                         0, 0, 0, 0, batt_mv, k, int(ts.timestamp()), 3, 0)
        frames.append((ts, header + _block(16966, uhf) + _block(60705, ps)))
    return frames


# ---------- API ----------

def get_health() -> dict:
    now = datetime.now(timezone.utc)
    if _cache.get("until", now) > now:
        return _cache["data"]

    source, frames, note = "simulated", [], None
    try:
        frames = _from_satnogs()
        source = "satnogs"
    except Exception as exc:
        note = f"SatNOGS DB request failed: {exc}"
    if not frames:
        frames, source = _from_file(), "ground-station file"
    if not frames:
        frames, source = simulated_frames(), "simulated"

    points, failed = [], 0
    for ts, raw in sorted(frames):
        values = decode_frame(raw)
        if values:
            points.append({"t": ts.isoformat(timespec="seconds"), **values})
        else:
            failed += 1

    data = {
        "source": source,
        "simulated": source == "simulated",
        "frames": len(frames),
        "decoded": len(points),
        "failed": failed,
        "note": note,
        "units_confirmed": False,  # flip once Orbital Space confirms the scaling
        "latest": points[-1] if points else None,
        "series": points,
    }
    _cache.update(data=data, until=now + timedelta(minutes=CACHE_MINUTES))
    return data
