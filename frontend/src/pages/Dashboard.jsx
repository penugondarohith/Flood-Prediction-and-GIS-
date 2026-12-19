import { useEffect, useState } from "react";
import {
  AlertTriangle,
  CloudRain,
  Compass,
  Droplets,
  MapPin,
  Mountain,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { getDashboard } from "../services/api";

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

  const loadDashboard = () => {
    setLoading(true);
    setError("");
    getDashboard()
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
                ? `The map contains ${data.observed_location_count} observed geographic records, not model predictions.`
                : "No model-generated GeoJSON is available. Model-risk statistics are therefore not reported."}
            </p>
          </div>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title={predictionsAvailable ? "Model-Predicted Locations" : "Observed Map Locations"}
          value={predictionsAvailable ? data?.total_monitored_locations ?? 0 : data?.observed_location_count ?? 0}
          icon={MapPin}
          accent="blue"
        />
        <StatCard
          title="Flood-Risk Locations"
          value={predictionsAvailable ? data?.flood_risk_locations ?? 0 : "—"}
          subtitle={predictionsAvailable ? "" : "No model predictions"}
          icon={Droplets}
          accent="red"
        />
        <StatCard
          title="Low-Risk Locations"
          value={data?.risk_classification_available ? data?.low_risk_locations ?? 0 : "—"}
          subtitle={data?.risk_classification_available ? "" : "Risk categories not calibrated"}
          icon={ShieldCheck}
          accent="green"
        />
        <StatCard
          title="Moderate / High Risk"
          value={data?.risk_classification_available
            ? `${data?.moderate_risk_locations ?? 0} / ${data?.high_risk_locations ?? 0}`
            : "—"}
          subtitle={data?.risk_classification_available ? "Moderate / High" : "Risk categories not calibrated"}
          icon={ShieldAlert}
          accent="amber"
        />
      </div>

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
          Latest Prediction Status
        </h3>
        {data?.latest_prediction ? (
          <div className="mt-3 grid gap-3 text-sm sm:grid-cols-4">
            <div>
              <span className="text-xs text-slate-500">Prediction</span>
              <p className="font-semibold text-slate-900">
                {data.latest_prediction.predicted_label}
              </p>
            </div>
            <div>
              <span className="text-xs text-slate-500">Probability</span>
              <p className="font-semibold text-slate-900">
                {data.latest_prediction.flood_probability !== null
                  ? `${(data.latest_prediction.flood_probability * 100).toFixed(1)}%`
                  : "N/A"}
              </p>
            </div>
            <div>
              <span className="text-xs text-slate-500">Rainfall</span>
              <p className="font-semibold text-slate-900">
                {data.latest_prediction.rainfall} mm/day
              </p>
            </div>
            <div>
              <span className="text-xs text-slate-500">Timestamp</span>
              <p className="font-semibold text-slate-900">
                {new Date(data.latest_prediction.created_at).toLocaleString()}
              </p>
            </div>
          </div>
        ) : (
          <p className="mt-2 text-sm text-slate-500">
            {predictionsAvailable
              ? "No prediction has been recorded by the current trained model yet."
              : "Prediction history is unavailable while a validated trained model is not active."}
          </p>
        )}
      </div>
    </div>
  );
}
