// "Sky plot": the pass drawn as seen from the ground station, looking up.
// The centre is straight overhead (elevation 90°), the outer ring is the horizon (0°),
// and the compass letters are the azimuth. North is at the top.

const SIZE = 220
const C = SIZE / 2      // centre
const R = SIZE / 2 - 18 // radius of the horizon ring (room left for N/E/S/W)

// (azimuth, elevation) in degrees -> x, y on the plot
function toXY(az, el) {
  const r = ((90 - el) / 90) * R          // higher in the sky = closer to the centre
  const a = (az * Math.PI) / 180          // 0° = up (north), 90° = right (east)
  return [C + r * Math.sin(a), C - r * Math.cos(a)]
}

export default function SkyPlot({ track }) {
  const pts = track.map((p) => toXY(p.az, p.el))
  const top = track.reduce((best, p, i) => (p.el > track[best].el ? i : best), 0)
  const [ax, ay] = pts[0]
  const [lx, ly] = pts[pts.length - 1]
  const [tx, ty] = pts[top]

  return (
    <figure className="skyplot">
      <svg viewBox={`0 0 ${SIZE} ${SIZE}`} role="img"
           aria-label={`Sky plot: rises at ${track[0].az.toFixed(0)}° ${track[0].dir}, sets at ${track.at(-1).az.toFixed(0)}° ${track.at(-1).dir}`}>
        {/* elevation rings: horizon, 30°, 60° */}
        {[0, 30, 60].map((el) => (
          <circle key={el} cx={C} cy={C} r={((90 - el) / 90) * R} className="sky-ring" />
        ))}
        <line x1={C - R} x2={C + R} y1={C} y2={C} className="sky-ring" />
        <line x1={C} x2={C} y1={C - R} y2={C + R} className="sky-ring" />
        <text x={C + 3} y={C - ((90 - 30) / 90) * R - 2} className="sky-tick">30°</text>
        <text x={C + 3} y={C - ((90 - 60) / 90) * R - 2} className="sky-tick">60°</text>
        {[['N', C, 12], ['E', SIZE - 8, C + 4], ['S', C, SIZE - 4], ['W', 8, C + 4]].map(([t, x, y]) => (
          <text key={t} x={x} y={y} className="sky-dir">{t}</text>
        ))}

        {/* the pass itself */}
        <polyline points={pts.map((p) => p.join(',')).join(' ')} className="sky-path" />
        <circle cx={ax} cy={ay} r="4" className="sky-dot" />
        <circle cx={tx} cy={ty} r="4" className="sky-dot top" />
        <circle cx={lx} cy={ly} r="4" className="sky-dot end" />
        <text x={ax + 6} y={ay - 6} className="sky-label">Rise</text>
        <text x={tx + 6} y={ty - 6} className="sky-label">Top</text>
        <text x={lx + 6} y={ly - 6} className="sky-label">Set</text>
      </svg>
      <figcaption className="muted">
        Looking up from the ground station. Centre = overhead, edge = horizon.
      </figcaption>
    </figure>
  )
}
