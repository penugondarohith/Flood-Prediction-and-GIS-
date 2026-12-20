import { useEffect, useState } from "react";
import {
  AlertTriangle,
  CloudRain,
  Compass,
  Droplets,
  MapPin,
  Mountain,
  ShieldCheck,
} from "lucide-react";
import {
  generateFloodPredictions,
  getDashboardOverview,
} from "../services/api";

function StatCard({ title, value, subtitle, icon: Icon, accent = "blue" }) {
  const colors = {
    blue: "bg-blue-50 text-blue-600 border-blue-200",
    green: "bg-emerald-50 text-emerald-600 border-emerald-200",
    amber: "bg-amber-50 text-amber-600 border-amber-200",
    red: "bg-red-50 text-red-600 border-red-200",
  };
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
            {title}
          </p>
          <p className="mt-2 text-2xl font-bold text-slate-900">{value}</p>
          {subtitle && (
            <p className="mt-1 text-xs text-slate-500">{subtitle}</p>
          )}
        </div>
        <div className={`rounded-lg border p-2.5 ${colors[accent] || colors.blue}`}>
          <Icon className="h-5 w-5" />
        </div>
      </div>
    </div>
  );
}

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [generationLoading, setGenerationLoading] = useState(false);
  const [generationMessage, setGenerationMessage] = useState("");

  const loadDashboard = () => {
    setLoading(true);
    setError("");
    getDashboardOverview()
      .then((res) => setData(res.data))
      .catch((err) => {
        const message = err.response?.data?.error;
        setError(message || "Failed to load dashboard data. The backend API may be offline.");
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const generatePredictions = async () => {
    setGenerationLoading(true);
    setGenerationMessage("");
    try {
      const response = await generateFloodPredictions();
      setGenerationMessage(response.data.message || "Predictions generated.");
      loadDashboard();
    } catch (err) {
      setGenerationMessage(
        err.response?.data?.reason ||
          err.response?.data?.error ||
          "Prediction generation is currently unavailable."
      );
    } finally {
      setGenerationLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center text-slate-500">
        Loading dashboard statistics...
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-between rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        <span>{error}</span>
        <button
          type="button"
          onClick={loadDashboard}
          className="ml-4 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
        >
          Retry
        </button>
      </div>
    );
  }

  const fmt = (val, unit = "") =>
    val !== null && val !== undefined ? `${val}${unit}` : "N/A";
  const predictionsAvailable = data?.model_predictions_available === true;
  const modelStatus = data?.prediction_status;
  const predictionCount = data?.prediction_count ?? 0;
  const statusLabel = {
    ready: "Ready",
    blocked: "Blocked",
    geography_unverified: "Geography not verified",
    prediction_inputs_unavailable: "Prediction inputs unavailable",
    predictions_not_generated: "Predictions not generated",
  }[modelStatus?.status] || "Unavailable";

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Overview Dashboard</h2>
        <p className="mt-1 text-sm text-slate-500">
          {predictionsAvailable
            ? "Summary of model-generated geospatial predictions."
            : "Observed geographic records are shown separately; no current model predictions are available."}
        </p>
      </div>

      {!predictionsAvailable && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">No Current Model Prediction Data</p>
            <p className="mt-0.5 text-xs">
              {data?.geojson_data_type === "observed_locations"
                ? `The map contains ${data.observed_location_count} observed records, not model predictions.`
                : "No model-generated GeoJSON is available. Model-risk statistics are therefore not reported."}
            </p>
            {modelStatus?.reason && (
              <p className="mt-1 text-xs">{modelStatus.reason}</p>
            )}
            {!!modelStatus?.missing_requirements?.length && (
              <ul className="mt-2 list-inside list-disc space-y-0.5 text-xs">
                {modelStatus.missing_requirements.map((requirement) => (
                  <li key={requirement}>{requirement}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Observed Map Records"
          value={data?.observed_location_count ?? 0}
          subtitle="Observed data, not predictions"
          icon={MapPin}
          accent="blue"
        />
        <StatCard
          title="Current Model Predictions"
          value={predictionCount}
          subtitle={predictionsAvailable ? "Validated prediction GeoJSON" : "No current predictions"}
          icon={Droplets}
          accent={predictionsAvailable ? "red" : "amber"}
        />
        <StatCard
          title="Predicted Flood"
          value={predictionsAvailable ? data?.predicted_flood_count ?? 0 : "—"}
          subtitle={predictionsAvailable ? "Model class 1" : "Unavailable"}
          icon={Droplets}
          accent="red"
        />
        <StatCard
          title="Predicted No Flood"
          value={predictionsAvailable ? data?.predicted_no_flood_count ?? 0 : "—"}
          subtitle={predictionsAvailable ? "Model class 0" : "Unavailable"}
          icon={ShieldCheck}
          accent="green"
        />
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900">Predicted Flood-Risk Distribution</h3>
        {predictionsAvailable ? (
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ["Low", data?.low_risk_locations, "bg-emerald-500"],
            ["Moderate", data?.moderate_risk_locations, "bg-yellow-500"],
            ["High", data?.high_risk_locations, "bg-orange-500"],
            ["Very High", data?.very_high_risk_locations, "bg-red-600"],
          ].map(([label, count, color]) => (
            <div key={label} className="rounded-lg bg-slate-50 p-3">
              <div className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-2 font-medium text-slate-700">
                  <span className={`h-2.5 w-2.5 rounded-full ${color}`} />
                  {label}
                </span>
                <span className="font-bold text-slate-900">{count ?? 0}</span>
              </div>
              <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200">
                <div
                  className={`h-full ${color}`}
                  style={{
                    width: `${predictionCount ? Math.min(100, ((count ?? 0) / predictionCount) * 100) : 0}%`,
                  }}
                />
              </div>
            </div>
          ))}
        </div>
        ) : (
        <p className="mt-2 text-sm text-slate-500">
          Risk distribution is only shown for current model-generated predictions.
        </p>
        )}
      </section>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          title="Average Rainfall"
          value={predictionsAvailable ? fmt(data?.average_rainfall_mm, " mm/day") : "N/A"}
          icon={CloudRain}
          accent="blue"
        />
        <StatCard
          title="Average Elevation"
          value={predictionsAvailable ? fmt(data?.average_elevation_m, " m") : "N/A"}
          icon={Mountain}
          accent="blue"
        />
        <StatCard
          title="Avg Distance from River"
          value={predictionsAvailable ? fmt(data?.average_river_distance_m, " m") : "N/A"}
          icon={Compass}
          accent="blue"
        />
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900">
          Flood Prediction Model Status
        </h3>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
          <span className={`rounded-full px-3 py-1 font-semibold ${
            predictionsAvailable
              ? "bg-emerald-100 text-emerald-800"
              : "bg-amber-100 text-amber-800"
          }`}>
            {statusLabel}
          </span>
          <span className="text-slate-600">
            Scope: {modelStatus?.requested_geographic_scope || "Asia, including India"}
          </span>
          {modelStatus?.model_version && (
            <span className="text-slate-600">
              Model: {modelStatus.model_version}
            </span>
          )}
          {modelStatus?.model_training_date_utc && (
            <span className="text-slate-600">
              Trained: {new Date(modelStatus.model_training_date_utc).toLocaleString()}
            </span>
          )}
          <button
            type="button"
            onClick={generatePredictions}
            disabled={generationLoading}
            className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {generationLoading
              ? "Refreshing..."
              : predictionsAvailable
                ? "Refresh Predictions"
                : "Generate Predictions"}
          </button>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Latest prediction output: {data?.latest_prediction_timestamp
            ? new Date(data.latest_prediction_timestamp).toLocaleString()
            : "timestamp not recorded by this prediction source"}
        </p>
        {generationMessage && (
          <p className="mt-3 text-sm text-slate-600" role="status">
            {generationMessage}
          </p>
        )}
        {data?.risk_classification_available && (
          <p className="mt-3 text-xs text-slate-500">
            Calibrated risk categories: {data.low_risk_locations} low, {data.moderate_risk_locations} moderate, {data.high_risk_locations} high, {data.very_high_risk_locations} very high.
          </p>
        )}
        {!predictionsAvailable && !modelStatus?.missing_requirements?.length && (
          <p className="mt-2 text-sm text-slate-500">
            No current model-prediction GeoJSON is available.
          </p>
        )}
        {modelStatus?.reason && (
          <p className="mt-3 text-xs text-slate-500">{modelStatus.reason}</p>
        )}
        {!modelStatus?.reason && !predictionsAvailable && (
          <p className="mt-2 text-sm text-slate-500">
            Prediction history is not treated as a current model output without verified model provenance.
          </p>
        )}
      </div>
    </div>
  );
}
