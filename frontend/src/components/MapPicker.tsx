import 'leaflet/dist/leaflet.css'
import { useEffect } from 'react'
import { CircleMarker, MapContainer, TileLayer, useMap, useMapEvents } from 'react-leaflet'

type LatLng = { lat: number; lng: number }

function ClickToPlace({ onChange }: { onChange: (p: LatLng) => void }) {
  useMapEvents({
    click: (e) => onChange({ lat: +e.latlng.lat.toFixed(6), lng: +e.latlng.lng.toFixed(6) }),
  })
  return null
}

/** Move the view when the pin moves or, before a pin exists, when the city changes. */
function FollowCentre({ lat, lng, zoom }: { lat: number; lng: number; zoom: number }) {
  const map = useMap()
  useEffect(() => {
    map.setView({ lat, lng }, zoom)
  }, [map, lat, lng, zoom])
  return null
}

export default function MapPicker({
  value,
  centre,
  onChange,
}: {
  value: LatLng | null
  centre: LatLng
  onChange: (p: LatLng) => void
}) {
  const focus = value ?? centre
  return (
    <div className="map-picker">
      <MapContainer center={focus} zoom={value ? 16 : 12} scrollWheelZoom className="map">
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <FollowCentre lat={focus.lat} lng={focus.lng} zoom={value ? 16 : 12} />
        <ClickToPlace onChange={onChange} />
        {value && (
          <CircleMarker
            center={value}
            radius={9}
            pathOptions={{ color: '#ffffff', weight: 3, fillColor: '#0f766e', fillOpacity: 1 }}
          />
        )}
      </MapContainer>
      <p className="muted small">
        {value
          ? `Pinned at ${value.lat.toFixed(5)}, ${value.lng.toFixed(5)}. Click again to move it.`
          : 'Click the map on your building. Tenants only see the area, not the exact spot.'}
      </p>
    </div>
  )
}
