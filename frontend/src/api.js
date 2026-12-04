// Calls to our Python backend. "/api/..." is forwarded to port 8000 by vite.config.js.

async function getJson(url) {
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${url} -> HTTP ${res.status}`)
  return res.json()
}

export const fetchTle = () => getJson('/api/tle')
export const fetchPasses = () => getJson('/api/passes?count=3')
export const fetchPhotos = () => getJson('/api/photos')
export const fetchAiStatus = () => getJson('/api/ai/status')

// Ask the backend to label + caption one photo with Claude (cached after the first time).
export async function analyzePhoto(id) {
  const res = await fetch(`/api/photos/${id}/ai`, { method: 'POST' })
  const body = await res.json()
  if (!res.ok) throw new Error(body.detail || `HTTP ${res.status}`)
  return body
}
export const fetchHealth = () => getJson('/api/health')
