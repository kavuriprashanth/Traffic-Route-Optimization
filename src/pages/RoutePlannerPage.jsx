import PageHeader from '../components/layout/PageHeader.jsx';
import StatusNotice from '../components/common/StatusNotice.jsx';

export default function RoutePlannerPage() {
  return (
    <div className="space-y-4">
      <PageHeader
        title="Route Planner"
        subtitle="Real road geometry routing with alternative comparison and segment-level BPR congestion."
        badge="Planned — Phase 4"
      />
      <StatusNotice tone="info" title="Scaffold — not yet implemented">
        Full-bleed OpenStreetMap planner, backend geocoding proxy, vehicle costing modes
        (car, motorcycle, truck), route alternatives, turn-by-turn directions, and optional GPS
        follow will be implemented in Phase 4 once the Phase 3 routing proxy API is live.
      </StatusNotice>
    </div>
  );
}
