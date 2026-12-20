import { Navigate, Route, Routes } from 'react-router-dom';
import AppShell from './components/layout/AppShell.jsx';
import OverviewPage from './pages/OverviewPage.jsx';
import RoutePlannerPage from './pages/RoutePlannerPage.jsx';
import TrafficIntelligencePage from './pages/TrafficIntelligencePage.jsx';
import AlgorithmComparisonPage from './pages/AlgorithmComparisonPage.jsx';
import BenchmarkArenaPage from './pages/BenchmarkArenaPage.jsx';
import AnalyticsPage from './pages/AnalyticsPage.jsx';

export default function App() {
  return (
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
  );
}
