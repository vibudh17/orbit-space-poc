/*
  Orbit math for the browser, using satellite.js (a JavaScript port of SGP4).

  The idea in three steps:
    1. TLE  --twoline2satrec-->  "satrec" (the orbit, decoded into numbers)
    2. satrec + a time --propagate-->  position & velocity in ECI coordinates
       ECI = Earth-Centred Inertial: x/y/z in km from Earth's centre, with axes
       fixed to the stars. The Earth spins *inside* this frame.
    3. ECI + "how far Earth has rotated" (GMST) --eciToGeodetic--> lat, lon, height
       GMST = Greenwich Mean Sidereal Time, i.e. the angle Earth has turned.
       Same satellite position in space gives a different lat/lon an hour later,
       because the ground has moved underneath it.
*/
import {
  twoline2satrec, propagate, gstime, eciToGeodetic, degreesLat, degreesLong,
} from 'satellite.js'

export function makeSatrec(tle) {
  return twoline2satrec(tle.line1, tle.line2)
}

// Where is the satellite at `date`? Returns null if SGP4 fails (e.g. broken TLE).
export function getSatState(satrec, date = new Date()) {
  const pv = propagate(satrec, date)
  if (!pv || !pv.position || !pv.velocity) return null

  const gmst = gstime(date)
  const geo = eciToGeodetic(pv.position, gmst) // radians + km

  // Speed = length of the velocity vector (Pythagoras in 3D), in km/s.
  // A low orbit is ~7.6 km/s: about 27,000 km/h, one lap of Earth in ~95 min.
  const { x, y, z } = pv.velocity
  const speedKms = Math.sqrt(x * x + y * y + z * z)

  return {
    lat: degreesLat(geo.latitude),
    lon: degreesLong(geo.longitude),
    altKm: geo.height, // height above the WGS84 ellipsoid (≈ sea level)
    speedKms,
  }
}

/*
  Ground track = the line on Earth directly under the satellite over time.
  We just ask "where is it?" every `stepSec` seconds, from `minutesBack` ago to
  `minutesAhead` ahead. Because Earth rotates under the orbit, each lap is
  shifted ~24 degrees west of the previous one.
*/
export function getGroundTrack(satrec, now = new Date(), minutesBack = 45, minutesAhead = 90, stepSec = 30) {
  const past = []
  const future = []
  for (let s = -minutesBack * 60; s <= minutesAhead * 60; s += stepSec) {
    const state = getSatState(satrec, new Date(now.getTime() + s * 1000))
    if (!state) continue
    const point = { lat: state.lat, lon: state.lon }
    if (s <= 0) past.push(point)
    if (s >= 0) future.push(point) // "now" goes in both so the two lines touch
  }
  return { past, future }
}
