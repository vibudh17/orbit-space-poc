import { useEffect, useMemo, useState } from 'react'
import Globe from './components/Globe.jsx'
import SidePanel from './components/SidePanel.jsx'
import Gallery from './components/Gallery.jsx'
import PhotoCard from './components/PhotoCard.jsx'
import { fetchTle, fetchPasses, fetchPhotos, fetchAiStatus, analyzePhoto } from './api'
import { makeSatrec, getSatState } from './orbit'

const CITIES = [
  { name: 'Dubai', lat: 25.2048, lon: 55.2708 },
  { name: 'Kuwait City', lat: 29.3759, lon: 47.9774 },
]
const PASSES_REFRESH_MS = 10 * 60_000

export default function App() {
  const [tle, setTle] = useState(null)
  const [passes, setPasses] = useState(null)
  const [error, setError] = useState(null)
  const [now, setNow] = useState(() => new Date())
  const [photos, setPhotos] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [aiEnabled, setAiEnabled] = useState(false)
  const [ai, setAi] = useState({ loadingId: null, error: null })
  const [aiTry, setAiTry] = useState(0) // bumped by the "Try again" button

  // Load the TLE once, and the pass list every 10 minutes.
  useEffect(() => {
    fetchTle().then(setTle).catch(() =>
      setError('Cannot reach the backend. Start it with: uvicorn main:app --reload --port 8000'))
    fetchPhotos().then((d) => setPhotos(d.photos)).catch(() => {})
    fetchAiStatus().then((d) => setAiEnabled(d.enabled)).catch(() => {})
    const loadPasses = () => fetchPasses().then(setPasses).catch(() => {})
    loadPasses()
    const t = setInterval(loadPasses, PASSES_REFRESH_MS)
    return () => clearInterval(t)
  }, [])

  // Step 3: when a photo is opened and has no AI caption yet, ask the backend for one.
  const selected = photos.find((p) => p.id === selectedId)
  const needsAi = aiEnabled && selected && !selected.caption_en
  useEffect(() => {
    if (!needsAi) return
    const id = selectedId
    setAi({ loadingId: id, error: null })
    analyzePhoto(id)
      .then((result) => {
        // Copy the labels/captions into that photo so the card (and gallery) update.
        setPhotos((list) => list.map((p) => (p.id === id ? { ...p, ...result } : p)))
        setAi({ loadingId: null, error: null })
      })
      .catch((e) => setAi({ loadingId: null, error: e.message, errorId: id }))
  }, [needsAi, selectedId, aiTry])

  // Esc closes the photo card.
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && setSelectedId(null)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  // Tick once per second so the side panel numbers update.
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(t)
  }, [])

  // Decode the TLE only when it changes (not every second).
  const satrec = useMemo(() => (tle ? makeSatrec(tle) : null), [tle])
  const state = satrec ? getSatState(satrec, now) : null

  return (
    <div className={selected ? "app photo-open" : "app"}>
      <Globe
        satrec={satrec} satName={tle ? tle.name.split(' (')[0] : ''} cities={CITIES}
        photos={photos} selectedId={selectedId} onSelectPhoto={setSelectedId}
      />
      <SidePanel tle={tle} state={state} passes={passes} now={now} error={error} />
      <Gallery photos={photos} selectedId={selectedId} onSelect={setSelectedId} />
      <PhotoCard
        photo={selected} onClose={() => setSelectedId(null)}
        aiEnabled={aiEnabled} aiLoading={ai.loadingId === selectedId} aiError={ai.errorId === selectedId ? ai.error : null}
        onRetryAi={() => setAiTry((n) => n + 1)}
      />
    </div>
  )
}
