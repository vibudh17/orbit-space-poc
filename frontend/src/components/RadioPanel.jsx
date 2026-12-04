// Ham radio pass helper: where to point the antenna and what frequency to tune,
// for one pass. All numbers come from the backend (backend/radio.py explains the maths).

import LineChart from './LineChart.jsx'
import SkyPlot from './SkyPlot.jsx'

const BLUE = '#338ced'
const ORANGE = '#e76624'
const DUBAI = 'Asia/Dubai'
const dayFmt = new Intl.DateTimeFormat('en-GB', {
  timeZone: DUBAI, weekday: 'short', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
})
const hms = new Intl.DateTimeFormat('en-GB', { timeZone: DUBAI, hour: '2-digit', minute: '2-digit', second: '2-digit' })
const mhz = (v) => v.toFixed(4) // 436.9600 = 100 Hz resolution, plenty for FM / GMSK

export default function RadioPanel({ city, pass, onClose }) {
  const r = pass.radio
  const times = r.track.map((p) => p.t)
  const key = [['Rise', r.aos], ['Top', r.tca], ['Set', r.los]]

  return (
    <div className="photo-card health-card" role="dialog" aria-label="Radio pass plan">
      <button className="close" onClick={onClose} aria-label="Close radio plan" title="Close (Esc)">×</button>
      <div className="photo-scroll photo-body">
        <h3>Radio pass · {city}</h3>
        <p className="muted">
          {dayFmt.format(new Date(pass.rise))} Dubai · {pass.duration_min} min · max {pass.max_elevation_deg}°
        </p>
        <p className="muted">
          RX = listen on downlink {r.downlink_mhz.toFixed(3)} MHz · TX = transmit on uplink {r.uplink_mhz.toFixed(3)} MHz, both Doppler-corrected
        </p>

        {/* The three moments a ground-station operator plans around */}
        <table className="radio-key">
          <thead>
            <tr><th></th><th>Time</th><th>Point at</th><th>RX MHz</th><th>TX MHz</th></tr>
          </thead>
          <tbody>
            {key.map(([label, p]) => (
              <tr key={label}>
                <th>{label}</th>
                <td>{hms.format(new Date(p.t))}</td>
                <td>{p.az.toFixed(0)}° {p.dir} · {p.el.toFixed(0)}°</td>
                <td>{mhz(p.rx_mhz)}</td>
                <td>{mhz(p.tx_mhz)}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <SkyPlot track={r.track} />

        <LineChart
          title="Doppler shift on the downlink" unit="kHz" digits={1} times={times}
          series={[{ name: 'Shift', color: BLUE, values: r.track.map((p) => p.rx_shift_khz) }]}
        />
        <LineChart
          title="Antenna elevation" unit="°" digits={0} times={times}
          series={[{ name: 'Elevation', color: ORANGE, values: r.track.map((p) => p.el) }]}
        />

        <details className="health-why" open>
          <summary>Tuning table (every 20 s)</summary>
          <div className="radio-table-wrap">
            <table className="radio-table">
              <thead>
                <tr><th>Time</th><th>Az</th><th>El</th><th>Range</th><th>RX MHz</th><th>TX MHz</th></tr>
              </thead>
              <tbody>
                {r.track.map((p) => (
                  <tr key={p.t}>
                    <td>{hms.format(new Date(p.t))}</td>
                    <td>{p.az.toFixed(0)}° {p.dir}</td>
                    <td>{p.el.toFixed(0)}°</td>
                    <td>{p.range_km} km</td>
                    <td>{mhz(p.rx_mhz)}</td>
                    <td>{mhz(p.tx_mhz)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>

        <details className="health-why">
          <summary>How is this calculated?</summary>
          While the satellite flies towards you its signal arrives higher in frequency, and lower
          as it flies away (the Doppler effect). At 7.6 km/s that is about ±10 kHz on 437 MHz, so
          the receiver must follow the RX column. The TX column is pre-shifted the other way so the
          satellite hears exactly {r.uplink_mhz.toFixed(3)} MHz. Pointing (azimuth = compass
          direction, elevation = angle above the horizon) comes from the same SGP4 orbit as the globe.
          Times are when the satellite is above 10°.
        </details>
      </div>
    </div>
  )
}
