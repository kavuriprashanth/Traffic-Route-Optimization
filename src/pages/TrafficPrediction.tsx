import React, { useState } from 'react';
import { Clock, TrendingUp, Cpu, AlertCircle, Calendar } from 'lucide-react';
import { api, TravelTimeEstimateResponse } from '../services/api';

export default function TrafficPredictionPage() {
  const [selectedHour, setSelectedHour] = useState<number>(18);
  const [vcRatio, setVcRatio] = useState<number>(0.85);
  const [freeFlowTime, setFreeFlowTime] = useState<number>(15);
  const [bprAlpha, setBprAlpha] = useState<number>(0.15);
  const [bprBeta, setBprBeta] = useState<number>(4.0);

  // Backend deterministic estimator query state
  const [estDist, setEstDist] = useState<number>(5.0);
  const [estSpeedLimit, setEstSpeedLimit] = useState<number>(50);
  const [estWeather, setEstWeather] = useState<number>(1.0);
  const [backendEstimate, setBackendEstimate] = useState<TravelTimeEstimateResponse | null>(null);
  const [estLoading, setEstLoading] = useState<boolean>(false);
  const [estError, setEstError] = useState<string | null>(null);

  // BPR Formula: t = t0 * (1 + alpha * (V/C)^beta)
  const predictedTravelTime = freeFlowTime * (1 + bprAlpha * Math.pow(vcRatio, bprBeta));
  const delayMinutes = Math.max(0, predictedTravelTime - freeFlowTime);

  const hourlyProfile = [
    { hour: '00:00', load: 0.15 },
    { hour: '02:00', load: 0.10 },
    { hour: '04:00', load: 0.12 },
    { hour: '06:00', load: 0.30 },
    { hour: '08:00', load: 0.82 },
    { hour: '09:00', load: 0.95 },
    { hour: '11:00', load: 0.65 },
    { hour: '13:00', load: 0.55 },
    { hour: '15:00', load: 0.60 },
    { hour: '17:00', load: 0.88 },
    { hour: '18:30', load: 1.05 },
    { hour: '20:00', load: 0.78 },
    { hour: '22:00', load: 0.40 }
  ];

  const handleQueryEstimator = async () => {
    setEstLoading(true);
    setEstError(null);
    const res = await api.estimateTravelTime({
      distance: estDist,
      speed_limit: estSpeedLimit,
      capacity: 2000,
      time_of_day: selectedHour,
      weather_factor: estWeather
    });
    if (res) {
      setBackendEstimate(res);
    } else {
      setEstError('Python FastAPI backend is offline. Start uvicorn on port 8000 to query /ml/predict.');
    }
    setEstLoading(false);
  };

  return (
    <div style={{ padding: '1.5rem', maxWidth: '1360px', margin: '0 auto', color: '#F1F5F9' }}>
      <div style={{ marginBottom: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
          <Clock size={20} color="#FFB547" />
          <h1 style={{ fontSize: '1.3rem', fontWeight: 700, margin: 0, color: '#F1F5F9' }}>
            Traffic Estimation &amp; BPR Congestion Dynamics
          </h1>
        </div>
        <p style={{ fontSize: '0.82rem', color: '#94A3B8', margin: 0 }}>
          Bureau of Public Roads (BPR) link-performance modeling and deterministic peak-hour travel-time estimation.
        </p>
      </div>

      <div style={{
        background: 'rgba(255, 181, 71, 0.08)',
        border: '1px solid rgba(255, 181, 71, 0.28)',
        borderRadius: '10px',
        padding: '0.75rem 1rem',
        display: 'flex',
        alignItems: 'center',
        gap: '0.75rem',
        marginBottom: '1.25rem',
        fontSize: '0.8rem',
        color: '#FFB547'
      }}>
        <AlertCircle size={17} style={{ flexShrink: 0 }} />
        <span>
          <strong>Simulation &amp; Estimator Notice:</strong> Traffic levels and travel-time forecasts on this page use deterministic BPR and diurnal peak-hour curves (not a trained ML / XGBoost model).
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.25rem', marginBottom: '1.5rem' }}>
        <div style={{
          background: '#0C1929',
          borderRadius: '12px',
          border: '1px solid rgba(148, 163, 184, 0.14)',
          padding: '1.25rem'
        }}>
          <h2 style={{ fontSize: '1rem', fontWeight: 600, margin: '0 0 0.85rem 0', color: '#00D9FF', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <TrendingUp size={17} />
            <span>Interactive BPR Delay Calculator</span>
          </h2>

          <div style={{
            background: '#07111F',
            padding: '0.7rem',
            borderRadius: '8px',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.84rem',
            color: '#00D9FF',
            marginBottom: '1rem',
            border: '1px solid rgba(148, 163, 184, 0.12)'
          }}>
            t = t₀ × [ 1 + α × (V / C)^β ]
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', marginBottom: '0.25rem' }}>
                <span style={{ color: '#94A3B8' }}>Volume / Capacity Ratio (V/C):</span>
                <span className="mono" style={{ fontWeight: 700, color: vcRatio > 0.9 ? '#FF5263' : '#18C98B' }}>{vcRatio.toFixed(2)}</span>
              </div>
              <input
                type="range"
                min="0.1"
                max="1.5"
                step="0.05"
                value={vcRatio}
                onChange={e => setVcRatio(parseFloat(e.target.value))}
                style={{ width: '100%', accentColor: '#00D9FF' }}
              />
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', marginBottom: '0.25rem' }}>
                <span style={{ color: '#94A3B8' }}>Free-Flow Travel Time (t₀):</span>
                <span className="mono" style={{ fontWeight: 700, color: '#F1F5F9' }}>{freeFlowTime} min</span>
              </div>
              <input
                type="range"
                min="5"
                max="60"
                step="1"
                value={freeFlowTime}
                onChange={e => setFreeFlowTime(parseInt(e.target.value, 10))}
                style={{ width: '100%', accentColor: '#00D9FF' }}
              />
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
              <div>
                <span style={{ fontSize: '0.75rem', color: '#94A3B8' }}>BPR α (scale): {bprAlpha}</span>
                <input
                  type="range"
                  min="0.05"
                  max="0.5"
                  step="0.05"
                  value={bprAlpha}
                  onChange={e => setBprAlpha(parseFloat(e.target.value))}
                  style={{ width: '100%', accentColor: '#9270FF' }}
                />
              </div>
              <div>
                <span style={{ fontSize: '0.75rem', color: '#94A3B8' }}>BPR β (exponent): {bprBeta}</span>
                <input
                  type="range"
                  min="2.0"
                  max="6.0"
                  step="0.5"
                  value={bprBeta}
                  onChange={e => setBprBeta(parseFloat(e.target.value))}
                  style={{ width: '100%', accentColor: '#9270FF' }}
                />
              </div>
            </div>

            <div style={{
              background: '#07111F',
              border: '1px solid rgba(0, 217, 255, 0.22)',
              borderRadius: '8px',
              padding: '0.9rem',
              display: 'grid',
              gridTemplateColumns: '1fr 1fr',
              gap: '0.75rem'
            }}>
              <div>
                <div style={{ fontSize: '0.68rem', color: '#94A3B8', textTransform: 'uppercase' }}>Congested Travel Time</div>
                <div className="mono" style={{ fontSize: '1.35rem', fontWeight: 700, color: '#00D9FF' }}>
                  {predictedTravelTime.toFixed(1)} <span style={{ fontSize: '0.8rem' }}>min</span>
                </div>
              </div>
              <div>
                <div style={{ fontSize: '0.68rem', color: '#94A3B8', textTransform: 'uppercase' }}>Traffic Delay Incurred</div>
                <div className="mono" style={{ fontSize: '1.35rem', fontWeight: 700, color: delayMinutes > 5 ? '#FF5263' : '#18C98B' }}>
                  +{delayMinutes.toFixed(1)} <span style={{ fontSize: '0.8rem' }}>min</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div style={{
          background: '#0C1929',
          borderRadius: '12px',
          border: '1px solid rgba(148, 163, 184, 0.14)',
          padding: '1.25rem'
        }}>
          <h2 style={{ fontSize: '1rem', fontWeight: 600, margin: '0 0 0.85rem 0', color: '#FFB547', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Calendar size={17} />
            <span>24-Hour Simulated Diurnal Profile</span>
          </h2>

          <p style={{ fontSize: '0.76rem', color: '#94A3B8', marginBottom: '1rem' }}>
            Simulated urban demand curve showing morning (08:00–10:30) and evening (17:00–20:00) peak saturation.
          </p>

          <div style={{ display: 'flex', alignItems: 'flex-end', gap: '0.4rem', height: '140px', paddingBottom: '1.5rem' }}>
            {hourlyProfile.map(item => {
              const heightPercent = Math.min(100, Math.round(item.load * 90));
              const isHeavy = item.load >= 0.85;
              const isSevere = item.load >= 1.0;
              return (
                <div key={item.hour} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', height: '100%', justifyContent: 'flex-end' }}>
                  <div
                    title={`${item.hour}: ${(item.load * 100).toFixed(0)}% simulated load`}
                    style={{
                      width: '100%',
                      height: `${heightPercent}%`,
                      background: isSevere ? '#FF5263' : isHeavy ? '#FF8A47' : item.load > 0.5 ? '#FFB547' : '#18C98B',
                      borderRadius: '4px 4px 0 0'
                    }}
                  />
                  <span style={{ fontSize: '0.62rem', color: '#64748B', marginTop: '0.35rem' }}>
                    {item.hour.slice(0, 2)}h
                  </span>
                </div>
              );
            })}
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.74rem', marginTop: '1rem', borderTop: '1px solid rgba(148,163,184,0.12)', paddingTop: '0.7rem' }}>
            <span style={{ color: '#18C98B' }}>● Off-peak (&lt;50%)</span>
            <span style={{ color: '#FFB547' }}>● Moderate (50–85%)</span>
            <span style={{ color: '#FF5263' }}>● Peak Saturation (&gt;85%)</span>
          </div>
        </div>
      </div>

      {/* Live FastAPI Deterministic Estimator Query */}
      <div style={{
        background: '#0C1929',
        borderRadius: '12px',
        border: '1px solid rgba(148, 163, 184, 0.14)',
        padding: '1.25rem'
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1rem' }}>
          <h3 style={{ fontSize: '0.98rem', fontWeight: 600, margin: 0, color: '#F1F5F9', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Cpu size={17} color="#9270FF" />
            <span>Backend Travel-Time Estimator (<code>POST /ml/predict</code>)</span>
          </h3>
          <button type="button" className="btn btn-sm btn-primary" onClick={handleQueryEstimator} disabled={estLoading}>
            {estLoading ? 'Estimating...' : 'Run Backend Estimator'}
          </button>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.85rem', marginBottom: '1rem', fontSize: '0.78rem' }}>
          <label style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem', color: '#94A3B8' }}>
            <span>Segment Distance (km): <strong className="mono" style={{ color: '#F1F5F9' }}>{estDist}</strong></span>
            <input type="range" min="1" max="50" step="0.5" value={estDist} onChange={e => setEstDist(parseFloat(e.target.value))} style={{ accentColor: '#00D9FF' }} />
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem', color: '#94A3B8' }}>
            <span>Speed Limit (km/h): <strong className="mono" style={{ color: '#F1F5F9' }}>{estSpeedLimit}</strong></span>
            <input type="range" min="20" max="100" step="5" value={estSpeedLimit} onChange={e => setEstSpeedLimit(parseInt(e.target.value, 10))} style={{ accentColor: '#00D9FF' }} />
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem', color: '#94A3B8' }}>
            <span>Hour of Day (0–23): <strong className="mono" style={{ color: '#F1F5F9' }}>{selectedHour}:00</strong></span>
            <input type="range" min="0" max="23" step="1" value={selectedHour} onChange={e => setSelectedHour(parseInt(e.target.value, 10))} style={{ accentColor: '#9270FF' }} />
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem', color: '#94A3B8' }}>
            <span>Weather Factor: <strong className="mono" style={{ color: '#F1F5F9' }}>{estWeather.toFixed(2)}</strong></span>
            <input type="range" min="0.5" max="1.0" step="0.05" value={estWeather} onChange={e => setEstWeather(parseFloat(e.target.value))} style={{ accentColor: '#18C98B' }} />
          </label>
        </div>

        {estError && (
          <div style={{ color: '#FFB547', fontSize: '0.78rem', marginBottom: '0.5rem' }}>{estError}</div>
        )}

        {backendEstimate && (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.75rem', background: '#07111F', padding: '0.85rem', borderRadius: '8px', border: '1px solid rgba(0, 217, 255, 0.2)' }}>
            <div>
              <div style={{ fontSize: '0.68rem', color: '#94A3B8' }}>Free-Flow Time</div>
              <strong className="mono">{backendEstimate.free_flow_mins} min</strong>
            </div>
            <div>
              <div style={{ fontSize: '0.68rem', color: '#94A3B8' }}>Estimated Travel Time</div>
              <strong className="mono" style={{ color: '#00D9FF' }}>{backendEstimate.predicted_travel_time_mins} min</strong>
            </div>
            <div>
              <div style={{ fontSize: '0.68rem', color: '#94A3B8' }}>Estimated Speed</div>
              <strong className="mono">{backendEstimate.predicted_speed_kmh} km/h</strong>
            </div>
            <div>
              <div style={{ fontSize: '0.68rem', color: '#94A3B8' }}>Congestion Ratio</div>
              <strong className="mono" style={{ color: backendEstimate.is_peak ? '#FF5263' : '#18C98B' }}>{backendEstimate.congestion_index}</strong>
            </div>
            <div>
              <div style={{ fontSize: '0.68rem', color: '#94A3B8' }}>Method</div>
              <span className="mono" style={{ fontSize: '0.72rem', color: '#9270FF' }}>Heuristic (BPR Peak)</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
