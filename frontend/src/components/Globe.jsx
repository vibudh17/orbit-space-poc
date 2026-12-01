/*
  The 3D globe (CesiumJS). We create the Cesium Viewer once and then add
  "entities" to it: the satellite, its ground track, and the two cities.

  Cesium thinks in Cartesian3 = x/y/z metres from Earth's centre. We use
  Cartesian3.fromDegrees(lon, lat, heightMetres) to convert from lat/lon.
*/
import { useEffect, useRef, useState } from 'react'
import {
  Viewer, ImageryLayer, UrlTemplateImageryProvider, Cartesian2, Cartesian3, Color,
  CallbackPositionProperty, CallbackProperty, LabelStyle, VerticalOrigin,
  PolylineGlowMaterialProperty, PolylineDashMaterialProperty, Credit,
  Rectangle, ScreenSpaceEventHandler, ScreenSpaceEventType, defined,
} from 'cesium'
import 'cesium/Build/Cesium/Widgets/widgets.css'
import { getSatState, getGroundTrack } from '../orbit'

const TRACK_REFRESH_MS = 60_000 // recompute the ground track once a minute

// Satellite photo basemap from Esri. Free for demos, needs no API key
// (Cesium's own default imagery needs a Cesium ion token, so we skip it).
const imagery = new UrlTemplateImageryProvider({
  url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
  maximumLevel: 18,
  credit: new Credit('Imagery © Esri, Maxar, Earthstar Geographics'),
})

const toCartesian = (p, heightM = 0) => Cartesian3.fromDegrees(p.lon, p.lat, heightM)

// Remove entities, unless the viewer was already destroyed (React dev mode
// mounts components twice, so cleanups can run after the viewer is gone).
const removeAll = (viewer, entities) => {
  if (!viewer.isDestroyed()) entities.forEach((e) => viewer.entities.remove(e))
}

export default function Globe({ satrec, satName, cities, photos, selectedId, onSelectPhoto }) {
  const containerRef = useRef(null)
  const viewerRef = useRef(null)
  const satEntityRef = useRef(null)
  const [following, setFollowing] = useState(false)
  const photoEntitiesRef = useRef({}) // photo id -> { marker, footprint }
  const onSelectRef = useRef(onSelectPhoto)
  onSelectRef.current = onSelectPhoto // always call the latest callback from Cesium's click handler

  // 1. Create the viewer once, with all the default buttons/widgets turned off.
  useEffect(() => {
    const viewer = new Viewer(containerRef.current, {
      baseLayer: new ImageryLayer(imagery),
      baseLayerPicker: false,
      geocoder: false,          // the search box needs a Cesium ion token
      animation: false,
      timeline: false,
      homeButton: false,
      sceneModePicker: true,    // lets you switch 3D globe / 2D map
      navigationHelpButton: false,
      fullscreenButton: false,
      infoBox: false,
      selectionIndicator: false,
    })
    viewer.scene.globe.enableLighting = true // day/night shading from the real sun position
    viewer.clock.shouldAnimate = true         // keep the clock running at real time

    // Start looking down at the Gulf from 18,000 km.
    viewer.camera.setView({ destination: Cartesian3.fromDegrees(52, 27, 18_000_000) })

    // Clicking a photo marker or footprint selects that photo;
    // clicking anywhere else on the globe closes the photo card.
    // (LEFT_CLICK only fires for a click, not when you drag to rotate the globe.)
    const clicks = new ScreenSpaceEventHandler(viewer.scene.canvas)
    clicks.setInputAction((e) => {
      const picked = viewer.scene.pick(e.position)
      const photoId = defined(picked) && picked.id?.properties?.photoId?.getValue()
      onSelectRef.current?.(photoId || null)
    }, ScreenSpaceEventType.LEFT_CLICK)

    viewerRef.current = viewer
    return () => {
      clicks.destroy()
      viewer.destroy()
    }
  }, [])

  // 2. City markers (Dubai, Kuwait City).
  useEffect(() => {
    const viewer = viewerRef.current
    if (!viewer || !cities?.length) return
    const added = cities.map((c) =>
      viewer.entities.add({
        position: toCartesian(c),
        point: { pixelSize: 8, color: Color.ORANGE, outlineColor: Color.WHITE, outlineWidth: 1 },
        label: {
          text: c.name, font: '13px sans-serif', fillColor: Color.WHITE,
          style: LabelStyle.FILL_AND_OUTLINE, outlineWidth: 3, outlineColor: Color.BLACK,
          verticalOrigin: VerticalOrigin.BOTTOM, pixelOffset: new Cartesian2(0, -10),
        },
      }),
    )
    return () => removeAll(viewer, added)
  }, [cities])

  // 3. The satellite and its ground track. Re-run when a new TLE arrives.
  useEffect(() => {
    const viewer = viewerRef.current
    if (!viewer || !satrec) return

    // Ask satellite.js where the satellite is *right now*. Cesium calls this
    // function every frame (~60x/second), which is why the dot moves smoothly.
    const satNow = () => getSatState(satrec, new Date())
    const satPosition = new CallbackPositionProperty(() => {
      const s = satNow()
      return s ? toCartesian(s, s.altKm * 1000) : undefined
    }, false)

    const sat = viewer.entities.add({
      name: satName,
      position: satPosition,
      point: { pixelSize: 12, color: Color.CYAN, outlineColor: Color.WHITE, outlineWidth: 2 },
      label: {
        text: satName, font: 'bold 14px sans-serif', fillColor: Color.CYAN,
        style: LabelStyle.FILL_AND_OUTLINE, outlineWidth: 3, outlineColor: Color.BLACK,
        verticalOrigin: VerticalOrigin.BOTTOM, pixelOffset: new Cartesian2(0, -14),
      },
    })
    satEntityRef.current = sat

    // Thin line from the satellite straight down to the ground ("nadir" line),
    // so you can see which point on Earth it is above.
    const nadir = viewer.entities.add({
      polyline: {
        positions: new CallbackProperty(() => {
          const s = satNow()
          return s ? [toCartesian(s, 0), toCartesian(s, s.altKm * 1000)] : []
        }, false),
        width: 1,
        material: Color.CYAN.withAlpha(0.6),
      },
    })

    // Ground track: past 45 min (dashed, dim) and next 90 min (glowing).
    const pastLine = viewer.entities.add({
      polyline: {
        positions: [], width: 2,
        material: new PolylineDashMaterialProperty({ color: Color.WHITE.withAlpha(0.6) }),
      },
    })
    const futureLine = viewer.entities.add({
      polyline: {
        positions: [], width: 6,
        material: new PolylineGlowMaterialProperty({ color: Color.CYAN, glowPower: 0.25 }),
      },
    })
    const drawTrack = () => {
      const { past, future } = getGroundTrack(satrec, new Date())
      pastLine.polyline.positions = past.map((p) => toCartesian(p))
      futureLine.polyline.positions = future.map((p) => toCartesian(p))
    }
    drawTrack()
    const timer = setInterval(drawTrack, TRACK_REFRESH_MS)

    return () => {
      clearInterval(timer)
      removeAll(viewer, [sat, nadir, pastLine, futureLine])
    }
  }, [satrec, satName])

  // 4. Photos: a thumbnail where each was taken + the box of ground it covers.
  useEffect(() => {
    const viewer = viewerRef.current
    if (!viewer || !photos?.length) return
    const byId = {}
    photos.forEach((p) => {
      const fp = p.footprint
      const footprint = viewer.entities.add({
        properties: { photoId: p.id },
        rectangle: {
          coordinates: Rectangle.fromDegrees(fp.west, fp.south, fp.east, fp.north),
          height: 0, // sit on the ellipsoid (needed for the outline to draw)
          material: Color.GOLD.withAlpha(0.12),
          outline: true,
          outlineColor: Color.GOLD.withAlpha(0.7),
        },
      })
      const marker = viewer.entities.add({
        properties: { photoId: p.id },
        position: toCartesian(p),
        point: { pixelSize: 6, color: Color.GOLD }, // still visible if the image fails to load
        billboard: {
          image: p.image_url,
          width: 40,
          height: 40,
          verticalOrigin: VerticalOrigin.BOTTOM,
          pixelOffset: new Cartesian2(0, -6),
          disableDepthTestDistance: Number.POSITIVE_INFINITY, // never hidden behind the globe surface
        },
      })
      byId[p.id] = { marker, footprint }
    })
    photoEntitiesRef.current = byId
    return () => removeAll(viewer, Object.values(byId).flatMap((e) => [e.marker, e.footprint]))
  }, [photos])

  // 5. When a photo is selected: highlight its footprint and fly the camera over it.
  useEffect(() => {
    const viewer = viewerRef.current
    if (!viewer) return
    Object.entries(photoEntitiesRef.current).forEach(([id, e]) => {
      const on = id === selectedId
      e.footprint.rectangle.material = Color.GOLD.withAlpha(on ? 0.3 : 0.12)
      e.footprint.rectangle.outlineColor = on ? Color.WHITE : Color.GOLD.withAlpha(0.7)
      e.marker.billboard.width = e.marker.billboard.height = on ? 64 : 40
    })
    const photo = photos?.find((p) => p.id === selectedId)
    if (photo) {
      viewer.trackedEntity = undefined
      setFollowing(false)
      // 1,500 km up and a bit south, looking north at the photo's location.
      viewer.camera.flyTo({ destination: Cartesian3.fromDegrees(photo.lon, photo.lat - 6, 1_500_000),
        orientation: { heading: 0, pitch: -Math.PI / 3, roll: 0 }, duration: 1.5 })
    }
  }, [selectedId, photos])

  // "Follow" makes the camera ride along with the satellite.
  const toggleFollow = () => {
    const viewer = viewerRef.current
    const next = !following
    viewer.trackedEntity = next ? satEntityRef.current : undefined
    if (!next) viewer.camera.flyTo({ destination: Cartesian3.fromDegrees(52, 27, 18_000_000) })
    setFollowing(next)
  }

  return (
    <div className="globe-wrap">
      <div ref={containerRef} className="globe" />
      <button className="follow-btn" onClick={toggleFollow} disabled={!satrec}>
        {following ? 'Stop following' : 'Follow satellite'}
      </button>
    </div>
  )
}
