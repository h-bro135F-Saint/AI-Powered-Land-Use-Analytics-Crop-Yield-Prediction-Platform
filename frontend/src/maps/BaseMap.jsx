import 'leaflet/dist/leaflet.css'
import { useEffect } from 'react'
import { CircleMarker, LayersControl, MapContainer, TileLayer, useMap, useMapEvents } from 'react-leaflet'

export const QASSIM = [26.33, 43.97]

function ClickHandler({ onPick }) {
  useMapEvents({ click: (e) => onPick?.([+e.latlng.lat.toFixed(5), +e.latlng.lng.toFixed(5)]) })
  return null
}

// Moves the map when `focus` changes (e.g. a region is chosen). MapContainer
// ignores later changes to its center prop, so clicks alone never pan the map.
function Focus({ focus }) {
  const map = useMap()
  useEffect(() => {
    if (focus) map.flyTo(focus.center, focus.zoom ?? map.getZoom(), { duration: 0.8 })
  }, [focus, map])
  return null
}

export default function BaseMap({ center = QASSIM, zoom = 9, height = 380, onPick, picked, focus, children }) {
  return (
    <MapContainer center={center} zoom={zoom} style={{ height }} className="z-0 w-full rounded-lg">
      <LayersControl position="topright">
        <LayersControl.BaseLayer checked name="Satellite (Esri)">
          <TileLayer
            url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
            attribution="Imagery © Esri, Maxar, Earthstar Geographics"
            maxZoom={18}
          />
        </LayersControl.BaseLayer>
        <LayersControl.BaseLayer name="Streets (OSM)">
          <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="© OpenStreetMap contributors" />
        </LayersControl.BaseLayer>
      </LayersControl>
      {onPick && <ClickHandler onPick={onPick} />}
      <Focus focus={focus} />
      {picked && <CircleMarker center={picked} radius={8} pathOptions={{ color: '#fff', weight: 2, fillColor: '#dc2626', fillOpacity: 1 }} />}
      {children}
    </MapContainer>
  )
}
