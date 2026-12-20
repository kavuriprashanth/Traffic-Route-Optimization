import { useEffect, useState } from 'react';
import { fetchHealth } from '../api/client.js';

/**
 * Checks the backend /api/v1/health endpoint once on mount.
 * Never reports "connected" unless the backend responds with HTTP 200.
 */
export function useHealth() {
  const [state, setState] = useState({
    status: 'checking',
    data: null,
    error: null,
  });

  useEffect(() => {
    let active = true;

    fetchHealth()
      .then((data) => {
        if (!active) return;
        setState({ status: 'online', data, error: null });
      })
      .catch((error) => {
        if (!active) return;
        setState({ status: 'offline', data: null, error: error.message });
      });

    return () => {
      active = false;
    };
  }, []);

  return state;
}
