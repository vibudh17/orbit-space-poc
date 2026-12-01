// Details of the selected photo, plus the AI labels and captions (step 3).
// App.jsx asks the backend to analyse the photo the first time it is opened.

const fmt = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Dubai', weekday: 'short', day: '2-digit', month: 'short',
  hour: '2-digit', minute: '2-digit', second: '2-digit',
})
const fmtLat = (v) => `${Math.abs(v).toFixed(3)}° ${v >= 0 ? 'N' : 'S'}`
const fmtLon = (v) => `${Math.abs(v).toFixed(3)}° ${v >= 0 ? 'E' : 'W'}`

export default function PhotoCard({ photo, onClose, aiEnabled, aiLoading, aiError, onRetryAi }) {
  if (!photo) return null
  const hasAi = photo.labels?.length || photo.caption_en || photo.caption_ar

  return (
    <div className="photo-card" role="dialog" aria-label={photo.title}>
      {/* The close button sits outside the scrolling area, so it is always visible. */}
      <button className="close" onClick={onClose} aria-label="Close photo" title="Close (Esc)">×</button>
      <div className="photo-scroll">
      <img
        src={photo.image_url} alt={photo.title}
        onError={(e) => { e.currentTarget.classList.add('img-failed') }}
      />
      <div className="photo-body">
        <h3>
          {photo.title}
          {photo.sample && <span className="badge">sample image</span>}
        </h3>
        <p className="muted">{fmt.format(new Date(photo.captured_at))} · Dubai time</p>
        <div className="photo-meta">
          <span>{fmtLat(photo.lat)}, {fmtLon(photo.lon)}</span>
          <span>alt {photo.alt_km} km</span>
          <span>covers ~{photo.footprint.width_km} km</span>
        </div>

        <div className="ai">
          {hasAi ? (
            <>
              <div className="labels">{photo.labels.map((l) => <span key={l} className="chip">{l}</span>)}</div>
              {photo.caption_en && <p>{photo.caption_en}</p>}
              {photo.caption_ar && <p className="ar" dir="rtl" lang="ar">{photo.caption_ar}</p>}
            </>
          ) : aiLoading ? (
            <p className="muted">✨ AI is looking at this photo…</p>
          ) : aiError ? (
            <div>
              <p className="ai-error">{aiError}</p>
              <button className="retry-btn" onClick={onRetryAi}>Try again</button>
            </div>
          ) : !aiEnabled ? (
            <p className="muted">AI is off. Add GEMINI_API_KEY to backend/.env and restart.</p>
          ) : null}
        </div>
      </div>
      </div>
    </div>
  )
}
