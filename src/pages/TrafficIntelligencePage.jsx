import PageHeader from '../components/layout/PageHeader.jsx';
import StatusNotice from '../components/common/StatusNotice.jsx';
import { HONEST_LABELS } from '../lib/constants.js';

export default function TrafficIntelligencePage() {
  return (
    <div className="space-y-4">
      <PageHeader
        title="Traffic Intelligence"
        subtitle="Congestion heatmap, incidents and trends. Source and model version always visible."
        badge={HONEST_LABELS.trafficModel}
      />
      <StatusNotice tone="info" title="Scaffold — planned for Phase 5">
        The segment-level BPR congestion map, incident add/clear controls, time-of-day and weather
        sliders, 24 h congestion index chart, and worst-corridor table will be wired in Phase 5.
      </StatusNotice>
    </div>
  );
}
