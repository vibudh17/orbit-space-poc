// Satellite health: battery, solar and temperatures decoded from telemetry frames.
// Data comes from GET /api/health (see backend/health.py for where frames come from).

import LineChart from './LineChart.jsx'

const BLUE = '#338ced'   // series colours (validated dark-mode palette, slots 1 and 2)
const ORANGE = '#e76624'
const when = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Dubai', weekday: 'short', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
})

function Tile({ label, value, sub }) {
  return (
    <div className="stat">
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
      {sub && <span className="stat-sub">{sub}</span>}
    </div>
  )
}

export default function HealthPanel({ data, error, onClose }) {
  const s = data?.series ?? []
  const times = s.map((p) => p.t)
  const col = (k) => s.map((p) => p[k] ?? null)
  const last = data?.latest

  return (
    <div className="photo-card health-card" role="dialog" aria-label="Satellite health">
      <button className="close" onClick={onClose} aria-label="Close health panel" title="Close (Esc)">×</button>
      <div className="photo-scroll photo-body">
        <h3>Satellite health</h3>
        {error && <p className="ai-error">{error}</p>}
        {!data && !error && <p className="muted">Decoding telemetry…</p>}
        {data && (
          <>
            {data.simulated ? (
              <p className="sim-banner">
                SIMULATED data: real decoder, made-up values. No real frames available yet
                (add SATNOGS_DB_TOKEN or ground-station frames).
              </p>
            ) : (
              <p className="muted">Source: {data.source} · {data.decoded} frames decoded</p>
            )}
            {last && (
              <>
                <p className="muted">Last frame {when.format(new Date(last.t))} (Dubai)</p>
                <div className="stats">
                  <Tile label="Battery" value={`${last.battery_v?.toFixed(2)} V`} />
                  <Tile label="Battery current" value={`${last.battery_a?.toFixed(2)} A`}
                        sub={last.battery_a >= 0 ? 'charging' : 'discharging'} />
                  <Tile label="Solar power" value={`${last.solar_w?.toFixed(2)} W`}
                        sub={last.solar_w > 0.1 ? 'in sunlight' : 'in shadow'} />
                  <Tile label="Board temp" value={`${last.board_temp_c?.toFixed(0)} °C`} />
                </div>
              </>
            )}
            <LineChart title="Battery voltage" unit="V" times={times}
                       series={[{ name: 'Battery', color: BLUE, values: col('battery_v') }]} />
            <LineChart title="Battery current" unit="A" times={times}
                       series={[{ name: 'Current', color: BLUE, values: col('battery_a') }]} />
            <LineChart title="Solar power" unit="W" times={times}
                       series={[{ name: 'Solar', color: BLUE, values: col('solar_w') }]} />
            <LineChart title="Temperatures" unit="°C" digits={0} times={times}
                       series={[{ name: 'Power board', color: BLUE, values: col('board_temp_c') },
                                { name: 'Radio amp', color: ORANGE, values: col('t_amp') }]} />
            <details className="health-why">
              <summary>Why is the public SatNOGS dashboard empty?</summary>
              QMR-KWT-2 sends telemetry as 9600-baud GMSK in Sputnix "USP" framing (436.950 MHz,
              callsign RS95S). Most SatNOGS stations can't demodulate USP, so almost no frames reach
              the database. The decoder (satnogs-decoders "sputnixusp") does exist: this panel uses it,
              so frames from Orbital Space's own ground station would show up here directly.
              {!data.units_confirmed && ' Units (mV, mA, °C) follow the Sputnix convention and still need confirming.'}
            </details>
          </>
        )}
      </div>
    </div>
  )
}
