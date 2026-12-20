import PageHeader from '../components/layout/PageHeader.jsx';
import StatusNotice from '../components/common/StatusNotice.jsx';

export default function AnalyticsPage() {
  return (
    <div className="space-y-4">
      <PageHeader
        title="Analytics"
        subtitle="Aggregate metrics computed from stored runs and simulated demand."
        badge="Planned — Phase 6"
      />
      <StatusNotice tone="info" title="Scaffold — planned for Phase 6">
        All summary charts and tables in this view will trace directly to recorded API runs and
        document the exact formula used for every metric.
      </StatusNotice>
    </div>
  );
}
