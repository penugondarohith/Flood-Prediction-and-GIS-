import { useEffect, useState } from "react";
import { Building2, FileText, Layers, Play, Satellite } from "lucide-react";
import {
  generateDecisionSupport,
  getEnvironmentalData,
  getFloodExtent,
  getImpactAssessment,
  getPipelineStatus,
  getSatelliteAvailability,
  runManualPipeline,
} from "../services/api";

export default function SatelliteIntelligence() {
  const [sat, setSat] = useState(null);
  const [extent, setExtent] = useState(null);
  const [envData, setEnvData] = useState(null);
  const [impact, setImpact] = useState(null);
  const [report, setReport] = useState(null);
  const [pipeline, setPipeline] = useState(null);

  useEffect(() => {
    getSatelliteAvailability().then((r) => setSat(r.data)).catch(() => setSat({ available: false }));
    getFloodExtent().then((r) => setExtent(r.data)).catch(() => {});
    getEnvironmentalData().then((r) => setEnvData(r.data)).catch(() => {});
    getImpactAssessment().then((r) => setImpact(r.data)).catch(() => setImpact({ available: false }));
    getPipelineStatus().then((r) => setPipeline(r.data)).catch(() => {});
  }, []);

  const handleGenerateReport = async () => {
    const r = await generateDecisionSupport();
    setReport(r.data);
  };

  const handleRunPipeline = async () => {
    const r = await runManualPipeline();
    setPipeline(r.data);
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">
          Satellite Monitoring &amp; Decision Support
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Sentinel-1 SAR availability, flood extent, data fusion, infrastructure exposure, and decision support.
        </p>
      </div>

      {/* Satellite & Flood Extent */}
      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <Satellite className="h-5 w-5 text-blue-600" />
            Sentinel-1 SAR Imagery
          </h3>
          {sat?.images?.length ? (
            <ul className="space-y-1.5 text-xs text-slate-700">
              {sat.images.map((img) => (
                <li key={img.id} className="rounded bg-slate-50 p-2">
                  <p className="font-semibold">{img.id}</p>
                  <p className="text-slate-500">{img.datetime} — {img.instrument}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">
              {sat?.error || "No Sentinel-1 scenes loaded."}
            </p>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <Layers className="h-5 w-5 text-blue-600" />
            Satellite Flood Extent &amp; Data Fusion
          </h3>
          <p className="text-xs text-slate-600">
            {extent?.available
              ? `Estimated Flooded Area: ${extent.estimated_area_sq_km} sq km`
              : extent?.message || "No verified flood_extent.geojson available."}
          </p>
          {envData && (
            <div className="rounded bg-slate-50 p-3 text-xs text-slate-600">
              <p>CRS: {envData.crs}</p>
              <p>Unified Dataset Ready: {envData.unified_dataset_ready ? "Yes" : "No"}</p>
            </div>
          )}
        </div>
      </div>

      {/* Impact Assessment & Pipeline */}
      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <Building2 className="h-5 w-5 text-amber-600" />
            Potential Infrastructure Exposure (OSM)
          </h3>
          {impact?.available ? (
            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <div className="rounded bg-slate-50 p-2">
                <p className="text-lg font-bold text-slate-900">
                  {impact.potential_exposure.hospitals_and_clinics}
                </p>
                <p className="text-slate-500">Hospitals/Clinics</p>
              </div>
              <div className="rounded bg-slate-50 p-2">
                <p className="text-lg font-bold text-slate-900">
                  {impact.potential_exposure.schools}
                </p>
                <p className="text-slate-500">Schools</p>
              </div>
              <div className="rounded bg-slate-50 p-2">
                <p className="text-lg font-bold text-slate-900">
                  {impact.potential_exposure.major_road_segments}
                </p>
                <p className="text-slate-500">Major Roads</p>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">
              {impact?.error || "Infrastructure query unavailable."}
            </p>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-slate-900">Processing Pipeline</h3>
            <button
              onClick={handleRunPipeline}
              className="inline-flex items-center gap-1 rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-700"
            >
              <Play className="h-3 w-3" /> Run Manual Check
            </button>
          </div>
          {pipeline && (
            <div className="text-xs text-slate-600 space-y-1">
              <p>Status: <strong>{pipeline.status}</strong></p>
              <p>Last Run: {pipeline.last_run || "Never"}</p>
              <p>{pipeline.last_message}</p>
            </div>
          )}
        </div>
      </div>

      {/* Decision Support Report */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <FileText className="h-5 w-5 text-blue-600" />
            Intelligent Decision Support Report
          </h3>
          <button
            onClick={handleGenerateReport}
            className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
          >
            Generate Report
          </button>
        </div>
        {report && (
          <pre className="max-h-72 overflow-auto rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
            {JSON.stringify(report, null, 2)}
          </pre>
        )}
      </div>
    </div>
  );
}
