import PageHeader from '../components/layout/PageHeader.jsx';
import StatusNotice from '../components/common/StatusNotice.jsx';
import { HONEST_LABELS } from '../lib/constants.js';

export default function AlgorithmComparisonPage() {
  return (
    <div className="space-y-4">
      <PageHeader
        title="Algorithm Comparison"
        subtitle="Single-scenario comparison across Dijkstra, A*, Classical GA, QIGA, and QUBO."
        badge={HONEST_LABELS.quantumNote}
      />
      <StatusNotice tone="warning" title="Execution model notice">
        QIGA and QUBO are classical algorithms executed on a normal CPU. They are benchmarked
        against a Frank-Wolfe equilibrium/system-optimum reference bound.
      </StatusNotice>
      <StatusNotice tone="info" title="Scaffold — planned for Phase 6">
        Results table (runtime, cost index, gap to bound), convergence chart, and runtime
        comparison chart will be connected after Phase 2 (solver core) and Phase 3 (API v1).
      </StatusNotice>
    </div>
  );
}
