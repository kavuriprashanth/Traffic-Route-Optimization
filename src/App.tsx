import React, { useState, useMemo, useEffect } from 'react';
import Navbar, { PageId } from './components/Layout/Navbar';
import { TrafficService } from './services/traffic';
import { api } from './services/api';
import { RouteResult } from './models/route';

import RouteOptimizationPage from './pages/RouteOptimization';
import BenchmarkArenaPage from './pages/BenchmarkArena';
import AlgorithmComparisonPage from './pages/AlgorithmComparison';
import MathTheoryPage from './pages/MathTheory';
import OverviewPage from './pages/Overview';
import LiveTrafficPage from './pages/LiveTraffic';
import IncidentsPage from './pages/Incidents';
import TrafficPredictionPage from './pages/TrafficPrediction';
import RoadNetworkPage from './pages/RoadNetwork';
import AnalyticsPage from './pages/Analytics';
import SystemInformationPage from './pages/SystemInformation';

export default function App() {
  const [currentPage, setCurrentPage] = useState<PageId>('route_optimization');
  const [isRoutePlannerOpen, setIsRoutePlannerOpen] = useState<boolean>(true);
  const [backendConnected, setBackendConnected] = useState<boolean>(false);
  const [routingProvider, setRoutingProvider] = useState<string>('Stadia Maps');
  const [routingConnected, setRoutingConnected] = useState<boolean>(false);
  const [latestRoutes, setLatestRoutes] = useState<RouteResult[]>([]);

  // Shared Traffic Model state across pages
  const trafficModel = useMemo(() => new TrafficService(), []);
  const [trafficModelVersion, setTrafficModelVersion] = useState<number>(0);

  useEffect(() => {
    let mounted = true;
    api.checkHealth().then((ok) => {
      if (mounted) setBackendConnected(ok);
    });
    return () => {
      mounted = false;
    };
  }, []);

  const handleTrafficModelChange = () => {
    setTrafficModelVersion((v) => v + 1);
  };

  return (
    <div className="platform-root">
      <Navbar
        currentPage={currentPage}
        onPageChange={setCurrentPage}
        routingProvider={routingProvider}
        apiConnected={routingConnected}
        backendConnected={backendConnected}
        isRoutePlannerOpen={isRoutePlannerOpen}
        onToggleRoutePlanner={() => setIsRoutePlannerOpen((prev) => !prev)}
      />

      <div className="platform-content">
        {currentPage === 'route_optimization' && (
          <RouteOptimizationPage
            trafficModel={trafficModel}
            trafficVersion={trafficModelVersion}
            onTrafficModelChange={handleTrafficModelChange}
            isRoutePlannerOpen={isRoutePlannerOpen}
            setIsRoutePlannerOpen={setIsRoutePlannerOpen}
            onOpenMathDoc={() => setCurrentPage('math_theory')}
            onRoutesComputed={setLatestRoutes}
            onRoutingStatusChange={(provider, connected) => {
              setRoutingProvider(provider);
              setRoutingConnected(connected);
            }}
          />
        )}

        {currentPage === 'route_comparison' && (
          <AlgorithmComparisonPage liveRoutes={latestRoutes} />
        )}

        {currentPage === 'benchmark_arena' && (
          <BenchmarkArenaPage />
        )}

        {currentPage === 'math_theory' && (
          <MathTheoryPage />
        )}

        {currentPage === 'overview' && (
          <div className="platform-page-scroll">
            <OverviewPage
              onNavigate={setCurrentPage}
              onOpenMathDoc={() => setCurrentPage('math_theory')}
            />
          </div>
        )}

        {currentPage === 'live_traffic' && (
          <LiveTrafficPage
            trafficModel={trafficModel}
            trafficVersion={trafficModelVersion}
            onTrafficModelChange={handleTrafficModelChange}
          />
        )}

        {currentPage === 'incidents' && (
          <div className="platform-page-scroll">
            <IncidentsPage
              trafficModel={trafficModel}
              trafficVersion={trafficModelVersion}
              onTrafficModelChange={handleTrafficModelChange}
            />
          </div>
        )}

        {currentPage === 'traffic_prediction' && (
          <div className="platform-page-scroll">
            <TrafficPredictionPage />
          </div>
        )}

        {currentPage === 'road_network' && (
          <div className="platform-page-scroll">
            <RoadNetworkPage />
          </div>
        )}

        {currentPage === 'analytics' && (
          <div className="platform-page-scroll">
            <AnalyticsPage liveRoutes={latestRoutes} trafficModel={trafficModel} />
          </div>
        )}

        {currentPage === 'system_info' && (
          <div className="platform-page-scroll">
            <SystemInformationPage />
          </div>
        )}
      </div>
    </div>
  );
}
