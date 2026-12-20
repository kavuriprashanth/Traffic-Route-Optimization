import PageHeader from '../components/layout/PageHeader.jsx';
import StatusNotice from '../components/common/StatusNotice.jsx';
import { HONEST_LABELS } from '../lib/constants.js';

export default function BenchmarkArenaPage() {
  return (
    <div className="space-y-4">
      <PageHeader
        title="Benchmark Arena"
        subtitle="Seed-reproducible multi-solver experiments with confidence intervals and exports."
        badge={HONEST_LABELS.quantumNote}
      />
      <StatusNotice tone="info" title="Scaffold — planned for Phase 6">
        Network selector, solver multi-select, fleet size, demand scale, seed, repeats,
        leaderboard (mean and 95% CI), convergence chart, run log, and JSON/CSV export will be
        implemented in Phase 6.
      </StatusNotice>
    </div>
  );
}
