import { createContext, useContext } from 'react';

export const LiveTrafficContext = createContext(null);

export function useLiveTraffic() {
  const ctx = useContext(LiveTrafficContext);
  if (!ctx) {
    throw new Error('useLiveTraffic must be used inside LiveTrafficProvider');
  }
  return ctx;
}
