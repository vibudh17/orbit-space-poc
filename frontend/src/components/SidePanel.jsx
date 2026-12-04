import { useState } from 'react'

// Live numbers + next passes. Pure display: all data comes in as props.

const DUBAI = 'Asia/Dubai'
const timeFmt = new Intl.DateTimeFormat('en-GB', {
  timeZone: DUBAI, weekday: 'short', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
})
const clockFmt = new Intl.DateTimeFormat('en-GB', {
  timeZone: DUBAI, hour: '2-digit', minute: '2-digit', second: '2-digit',
})
const hm = new Intl.DateTimeFormat('en-GB', { timeZone: DUBAI, hour: '2-digit', minute: '2-digit' })

const fmtLat = (v) => `${Math.abs(v).toFixed(3)}° ${v >= 0 ? 'N' : 'S'}`
const fmtLon = (v) => `${Math.abs(v).toFixed(3)}° ${v >= 0 ? 'E' : 'W'}`

function Stat({ label, value }) {
  return (
    <div className="stat">
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
    </div>
  )
}

export default function SidePanel({ tle, state, passes, now, error, onSelectPass, selectedPass }) {
  const stale = tle && tle.age_days > 3
  // On phones the panel is a bottom sheet: collapsed it shows only the live numbers.
  // (On desktop the CSS ignores this and always shows everything.)
  const [expanded, setExpanded] = useState(false)

  return (
    <aside className={expanded ? 'panel' : 'panel collapsed'}>
      <button className="panel-toggle" onClick={() => setExpanded(!expanded)}>
        {expanded ? 'Hide details ▾' : 'Passes & details ▴'}
      </button>
      <header>
        <h1>{tle ? tle.name.split(' (')[0] : 'QMR-KWT-2'}</h1>
        <p className="sub">1U CubeSat · NORAD {tle?.norad_id ?? 67291}</p>
        <p className="clock">{clockFmt.format(now)} <span>Dubai time</span></p>
      </header>

      {error && <div className="alert">{error}</div>}

      <section>
        <h2>Live position</h2>
        <div className="stats">
          <Stat label="Latitude" value={state ? fmtLat(state.lat) : '…'} />
          <Stat label="Longitude" value={state ? fmtLon(state.lon) : '…'} />
          <Stat label="Altitude" value={state ? `${state.altKm.toFixed(1)} km` : '…'} />
          <Stat label="Speed" value={state ? `${state.speedKms.toFixed(2)} km/s` : '…'} />
        </div>
        {state && <p className="hint">≈ {Math.round(state.speedKms * 3600).toLocaleString()} km/h</p>}
      </section>

      <section className="collapsible">
        <h2>Next passes <span className="muted">(above 10°) · tap for radio plan</span></h2>
        {!passes && !error && <p className="muted">Calculating…</p>}
        {passes?.cities.map((city) => (
          <div key={city.name} className="city">
            <h3>{city.name}</h3>
            {city.passes.length === 0 && <p className="muted">No passes in the next 4 days</p>}
            <ul>
              {city.passes.map((p) => (
                <li key={p.rise}>
                  <button
                    className={selectedPass?.pass.rise === p.rise && selectedPass?.city === city.name ? 'pass active' : 'pass'}
                    onClick={() => onSelectPass({ city: city.name, pass: p })}
                    title="Show Doppler-corrected frequencies and antenna pointing"
                  >
                    <span className="when">{timeFmt.format(new Date(p.rise))}</span>
                    <span className="muted">
                      – {hm.format(new Date(p.set))} · {p.duration_min} min · max {p.max_elevation_deg}°
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </section>

      {tle && (
        <footer className={stale ? 'tle stale collapsible' : 'tle collapsible'}>
          TLE: {tle.source} · epoch {tle.age_days.toFixed(1)} days old
          {stale && ' · out of date, positions may be off'}
        </footer>
      )}
    </aside>
  )
}
