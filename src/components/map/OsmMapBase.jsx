import { useEffect } from 'react';
import L from 'leaflet';
import { MapContainer, Marker, Popup, TileLayer, useMap, useMapEvents } from 'react-leaflet';
import { HYDERABAD_CENTER, HONEST_LABELS } from '../../lib/constants.js';

const INCIDENT_ICON = L.divIcon({
  className: 'meridian-incident-icon',
  html: '<span style="display:flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:9999px;background:#DC2626;color:#FFFFFF;font-family:Inter,sans-serif;font-weight:700;font-size:13px;border:2px solid #FFFFFF;box-shadow:0 1px 4px rgba(15,23,42,0.3);">!</span>',
  iconSize: [22, 22],
  iconAnchor: [11, 11],
  popupAnchor: [0, -12],
});

export function FitBounds({ positions, padding = [48, 48] }) {
  const map = useMap();

  useEffect(() => {
    if (!positions || positions.length < 2) return;
    const bounds = L.latLngBounds(positions);
    if (bounds.isValid()) {
      map.fitBounds(bounds, { padding, maxZoom: 15 });
    }
  }, [map, positions, padding]);

  return null;
}

export function RecenterMap({ center, zoom }) {
  const map = useMap();
  useEffect(() => {
    if (!center) return;
    map.setView(center, zoom ?? map.getZoom(), { animate: true });
  }, [map, center, zoom]);
  return null;
}

export function MapClickHandler({ onClick }) {
  useMapEvents({
    click(event) {
      if (onClick) onClick(event.latlng);
    },
  });
  return null;
}

export function IncidentMarker({ incident, onClear }) {
  if (incident.lat === null || incident.lat === undefined || incident.lng === null || incident.lng === undefined) {
    return null;
  }
  return (
    <Marker position={[incident.lat, incident.lng]} icon={INCIDENT_ICON}>
      <Popup>
        <div className="font-sans text-[12px] text-ink space-y-1 min-w-[160px]">
          <p className="font-semibold text-[13px]">{incident.label}</p>
          {incident.road_name && <p className="text-muted">{incident.road_name}</p>}
          <p className="text-muted">
            Capacity set to {Math.round(incident.capacity_multiplier * 100)}%
          </p>
          {onClear && (
            <button
              type="button"
              onClick={() => onClear(incident.id)}
              className="mt-1 rounded-control border border-border bg-surface px-2 py-0.5 text-[12px] font-medium text-[#B91C1C] hover:bg-[#FEF2F2] dark:text-[#F87171] dark:hover:bg-[#450A0A]"
            >
              Clear incident
            </button>
          )}
        </div>
      </Popup>
    </Marker>
  );
}

export default function OsmMapBase({
  center = HYDERABAD_CENTER,
  zoom = 12,
  preferCanvas = false,
  className = 'h-full w-full',
  children,
}) {
  return (
    <MapContainer
      center={center}
      zoom={zoom}
      preferCanvas={preferCanvas}
      className={className}
      scrollWheelZoom
    >
      <TileLayer
        attribution={HONEST_LABELS.osmAttribution}
        url={HONEST_LABELS.osmTileUrl}
      />
      {children}
    </MapContainer>
  );
}
