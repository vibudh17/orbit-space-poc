import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { viteStaticCopy } from 'vite-plugin-static-copy'

// Cesium is not just JavaScript: it also needs web workers, images and CSS
// that it loads at runtime. We copy those folders into /cesium and tell Cesium
// where to find them with CESIUM_BASE_URL (this is Cesium's official Vite setup).
const cesiumSource = 'node_modules/cesium/Build/Cesium'
const cesiumBaseUrl = 'cesium'
// Drop the 4 folders "node_modules/cesium/Build/Cesium" so files land at /cesium/Assets/...
const strip = { stripBase: 4 }

export default defineConfig({
  define: {
    CESIUM_BASE_URL: JSON.stringify(`/${cesiumBaseUrl}`),
  },
  plugins: [
    react(),
    viteStaticCopy({
      targets: [
        { src: `${cesiumSource}/ThirdParty`, dest: cesiumBaseUrl, rename: strip },
        { src: `${cesiumSource}/Workers`, dest: cesiumBaseUrl, rename: strip },
        { src: `${cesiumSource}/Assets`, dest: cesiumBaseUrl, rename: strip },
        { src: `${cesiumSource}/Widgets`, dest: cesiumBaseUrl, rename: strip },
      ],
    }),
  ],
  server: {
    // Anything the React app requests under /api goes to the Python backend.
    // Same origin for the browser = no CORS setup needed.
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
