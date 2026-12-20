import PageHeader from '../components/layout/PageHeader.jsx';
import StatusNotice from '../components/common/StatusNotice.jsx';
import { useHealth } from '../hooks/useHealth.js';
import { HONEST_LABELS } from '../lib/constants.js';

export default function OverviewPage() {
  const health = useHealth();

  return (
    <div className="space-y-4">
      <PageHeader
        title="Overview"
        subtitle="System status and workspace summary on one shared road graph."
        badge="Scaffold — Phase 0"
      />

      <StatusNotice tone="neutral" title="Backend connection">
        {health.status === 'checking' && <p>Checking FastAPI health endpoint...</p>}
        {health.status === 'online' && (
          <p>
            API reachable ({health.data?.service || 'meridian-api'} v{health.data?.version || '0.1.0'}
            ). Traffic state uses {HONEST_LABELS.trafficModel.toLowerCase()}.
          </p>
        )}
        {health.status === 'offline' && (
          <p>
            Backend API not currently reachable ({health.error}). Start the FastAPI server from{' '}
            <code>backend/</code> when testing live endpoints in Phase 3+.
          </p>
        )}
      </StatusNotice>

      <StatusNotice tone="info" title="Planned for Phase 4">
        KPI cards, the Hyderabad corridor map preview, hourly simulated activity chart,
        traffic-condition split, and recent runs table will be populated strictly from computed
        backend simulation and stored run outputs in Phase 4.
      </StatusNotice>
    </div>
  );
}
