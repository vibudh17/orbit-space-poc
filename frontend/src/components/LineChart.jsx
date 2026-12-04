// Tiny dependency-free line chart (inline SVG) with a hover crosshair + readout.
// series: [{ name, color, values: [number|null, ...] }]  (all the same length as `times`)

import { useState } from 'react'

const W = 300
const H = 64
const PAD = 4
const hm = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Dubai', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
})

export default function LineChart({ title, unit, times, series, digits = 2 }) {
  const [hover, setHover] = useState(null) // index of the point under the mouse
  const all = series.flatMap((s) => s.values).filter((v) => v != null)
  if (!all.length) return null
  let min = Math.min(...all)
  let max = Math.max(...all)
  if (min === max) { min -= 1; max += 1 }
  const n = times.length
  const x = (i) => PAD + (i / Math.max(n - 1, 1)) * (W - 2 * PAD)
  const y = (v) => H - PAD - ((v - min) / (max - min)) * (H - 2 * PAD)

  const onMove = (e) => {
    const box = e.currentTarget.getBoundingClientRect()
    const frac = (e.clientX - box.left) / box.width
    setHover(Math.max(0, Math.min(n - 1, Math.round(frac * (n - 1)))))
  }
  const i = hover ?? n - 1 // no hover: show the latest values
  const fmt = (v) => (v == null ? '–' : `${v.toFixed(digits)} ${unit}`)

  return (
    <figure className="chart">
      <figcaption>
        <span className="chart-title">{title}</span>
        <span className="chart-readout">
          {series.map((s) => (
            <span key={s.name}>
              {series.length > 1 && <i style={{ background: s.color }} />}
              {series.length > 1 ? `${s.name} ` : ''}{fmt(s.values[i])}
            </span>
          ))}
          <span className="chart-time">{hm.format(new Date(times[i]))}</span>
        </span>
      </figcaption>
      <svg
        viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
        aria-label={`${title}, from ${min.toFixed(digits)} to ${max.toFixed(digits)} ${unit}`}
        onMouseMove={onMove} onMouseLeave={() => setHover(null)}
        onTouchMove={(e) => onMove(e.touches[0] ? { ...e, clientX: e.touches[0].clientX, currentTarget: e.currentTarget } : e)}
      >
        <line x1={0} x2={W} y1={H - PAD} y2={H - PAD} className="chart-base" />
        {series.map((s) => (
          <polyline
            key={s.name} fill="none" stroke={s.color} strokeWidth="2" vectorEffect="non-scaling-stroke"
            strokeLinejoin="round" strokeLinecap="round"
            points={s.values.map((v, k) => (v == null ? null : `${x(k)},${y(v)}`)).filter(Boolean).join(' ')}
          />
        ))}
        {hover != null && <line x1={x(i)} x2={x(i)} y1={0} y2={H} className="chart-cross" vectorEffect="non-scaling-stroke" />}
      </svg>
      {/* Range of the whole chart, then the time span it covers (left edge → right edge) */}
      <div className="chart-scale">
        <span>Low {fmt(min)} · High {fmt(max)}</span>
        <span>{hm.format(new Date(times[0]))} → {hm.format(new Date(times[n - 1]))}</span>
      </div>
    </figure>
  )
}
