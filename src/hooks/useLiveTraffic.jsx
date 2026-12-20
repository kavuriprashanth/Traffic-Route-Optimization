import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchLiveTraffic, refreshLiveTraffic } from '../api/client.js';
import { LiveTrafficContext } from './liveTrafficContext.js';

export function LiveTrafficProvider({ children }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);
  const [intervalSec, setIntervalSec] = useState(60);
  const inFlightRef = useRef(false);

  const loadSnapshot = useCallback(async (force = false) => {
    if (inFlightRef.current) return;
    inFlightRef.current = true;
    if (force) setRefreshing(true);
    try {
      const res = force ? await refreshLiveTraffic() : await fetchLiveTraffic();
      setData(res);
      setError(null);
    } catch (err) {
      setError(err.message || 'Unable to reach live traffic endpoint.');
    } finally {
      inFlightRef.current = false;
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    if (!inFlightRef.current) {
      inFlightRef.current = true;
      fetchLiveTraffic()
        .then((res) => {
          if (!active) return;
          setData(res);
          setError(null);
        })
        .catch((err) => {
          if (!active) return;
          setError(err.message || 'Unable to reach live traffic endpoint.');
        })
        .finally(() => {
          inFlightRef.current = false;
          if (active) setLoading(false);
        });
    }
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!intervalSec || intervalSec <= 0) return undefined;
    const id = setInterval(() => {
      if (document.visibilityState === 'visible') {
        loadSnapshot(false);
      }
    }, intervalSec * 1000);
    return () => clearInterval(id);
  }, [intervalSec, loadSnapshot]);

  const connectionState = error ? 'offline' : data?.connection_state || 'loading';

  return (
    <LiveTrafficContext.Provider
      value={{
        data,
        loading,
        refreshing,
        error,
        connectionState,
        intervalSec,
        setIntervalSec,
        refresh: (force = true) => loadSnapshot(force),
      }}
    >
      {children}
    </LiveTrafficContext.Provider>
  );
}
