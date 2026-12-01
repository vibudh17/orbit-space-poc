// Strip of photo thumbnails, newest first. Clicking one selects it
// (App then flies the globe to it and opens the PhotoCard).

const fmt = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Dubai', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
})

export default function Gallery({ photos, selectedId, onSelect }) {
  if (!photos?.length) return null
  return (
    <div className="gallery">
      {photos.map((p) => (
        <button
          key={p.id}
          className={p.id === selectedId ? 'thumb active' : 'thumb'}
          onClick={() => onSelect(p.id === selectedId ? null : p.id)}
          title={p.title}
        >
          <img src={p.image_url} alt={p.title} loading="lazy" />
          <span>{fmt.format(new Date(p.captured_at))}</span>
        </button>
      ))}
    </div>
  )
}
