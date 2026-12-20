import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import AppShell from './components/layout/AppShell.jsx';

const OverviewPage = lazy(() => import('./pages/OverviewPage.jsx'));
const RoutePlannerPage = lazy(() => import('./pages/RoutePlannerPage.jsx'));
const TrafficIntelligencePage = lazy(() => import('./pages/TrafficIntelligencePage.jsx'));
const AlgorithmComparisonPage = lazy(() => import('./pages/AlgorithmComparisonPage.jsx'));
const BenchmarkArenaPage = lazy(() => import('./pages/BenchmarkArenaPage.jsx'));
const AnalyticsPage = lazy(() => import('./pages/AnalyticsPage.jsx'));

function PageFallback() {
  return (
    <div className="p-6 text-[13px] text-muted" role="status">
      Loading view...
    </div>
  );
}

export default function App() {
  return (
    <Suspense fallback={<PageFallback />}>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/planner" element={<RoutePlannerPage />} />
          <Route path="/traffic" element={<TrafficIntelligencePage />} />
          <Route path="/compare" element={<AlgorithmComparisonPage />} />
          <Route path="/benchmark" element={<BenchmarkArenaPage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
