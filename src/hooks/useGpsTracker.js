import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Browser Geolocation watcher for optional GPS follow on Route Planner.
 * Never fabricates positions when geolocation is unavailable or denied.
 */
export function useGpsTracker() {
  const watchIdRef = useRef(null);
  const [tracking, setTracking] = useState(false);
  const [position, setPosition] = useState(null);
  const [error, setError] = useState(null);

  const stop = useCallback(() => {
    if (watchIdRef.current !== null && typeof navigator !== 'undefined' && navigator.geolocation) {
      navigator.geolocation.clearWatch(watchIdRef.current);
      watchIdRef.current = null;
    }
    setTracking(false);
  }, []);

  const start = useCallback(() => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setError('Geolocation is not supported by this browser.');
      return;
    }
    setError(null);
    setTracking(true);
    watchIdRef.current = navigator.geolocation.watchPosition(
      (pos) => {
        setPosition({
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
          accuracyM: pos.coords.accuracy,
          timestamp: pos.timestamp,
        });
        setError(null);
      },
      (geoErr) => {
        setError(geoErr.message || 'Location permission denied.');
        stop();
      },
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 10000 }
    );
  }, [stop]);

  useEffect(() => stop, [stop]);

  return { tracking, position, error, start, stop };
}
