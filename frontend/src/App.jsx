import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";

const Dashboard = lazy(() => import("./pages/Dashboard"));
const FloodMap = lazy(() => import("./pages/FloodMap"));
const PredictFlood = lazy(() => import("./pages/PredictFlood"));
const Analytics = lazy(() => import("./pages/Analytics"));
const PredictionHistory = lazy(() => import("./pages/PredictionHistory"));
const ModelInfo = lazy(() => import("./pages/ModelInfo"));
const MonitoringAlerts = lazy(() => import("./pages/MonitoringAlerts"));
const HistoricalReports = lazy(() => import("./pages/HistoricalReports"));
const SatelliteIntelligence = lazy(() => import("./pages/SatelliteIntelligence"));
const DisasterResponse = lazy(() => import("./pages/DisasterResponse"));

export default function App() {
  return (
    <Layout>
      <Suspense
        fallback={
          <div className="flex h-64 items-center justify-center text-sm text-slate-500">
            Loading page...
          </div>
        }
      >
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/map" element={<FloodMap />} />
          <Route path="/predict" element={<PredictFlood />} />
          <Route path="/monitoring" element={<MonitoringAlerts />} />
          <Route path="/satellite" element={<SatelliteIntelligence />} />
          <Route path="/response" element={<DisasterResponse />} />
          <Route path="/analytics" element={<Analytics />} />
          <Route path="/historical" element={<HistoricalReports />} />
          <Route path="/history" element={<PredictionHistory />} />
          <Route path="/model-info" element={<ModelInfo />} />
        </Routes>
      </Suspense>
    </Layout>
  );
}
