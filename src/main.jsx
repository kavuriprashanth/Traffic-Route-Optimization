import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import 'leaflet/dist/leaflet.css';
import './index.css';
import { ThemeProvider } from './hooks/useTheme.jsx';
import { LiveTrafficProvider } from './hooks/useLiveTraffic.jsx';
import App from './App.jsx';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ThemeProvider>
      <LiveTrafficProvider>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </LiveTrafficProvider>
    </ThemeProvider>
  </StrictMode>
);
