import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle } from "lucide-react";
import { getAnalytics } from "../services/api";

function ChartCard({ title, children, empty }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h3 className="mb-4 text-sm font-semibold text-slate-900">{title}</h3>
      {empty ? (
        <div className="flex h-56 items-center justify-center text-xs text-slate-400">
          No data available for this chart yet.
        </div>
      ) : (
        <div className="h-64 w-full">{children}</div>
      )}
    </div>
  );
}

export default function Analytics() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    getAnalytics()
      .then((res) => setData(res.data))
      .catch((err) =>
        setError(err.response?.data?.error || "Failed to load analytics.")
      )
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center text-slate-500">
        Loading analytics...
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">
          Analytics &amp; Visualization
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Flood and flood-risk distributions.
        </p>
      </div>

      {!data?.model_predictions_available && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">Model Analytics Not Available</p>
            <p className="mt-0.5 text-xs">
              {data?.geojson_data_type === "observed_locations"
                ? "Observed locations and district flood-area aggregates are not model predictions and are not counted as flood/no-flood classifications."
                : "No current model-prediction GeoJSON is available, so prediction distributions are not shown."}
            </p>
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <ChartCard
          title="Model-Predicted Flood vs No-Flood"
          empty={!data?.flood_distribution?.length}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data?.flood_distribution || []}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Bar dataKey="count" fill="#2563eb" name="Locations" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Model-Predicted Risk Category Distribution"
          empty={!data?.risk_distribution?.length}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data?.risk_distribution || []}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Bar dataKey="count" fill="#d97706" name="Locations" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

      </div>
    </div>
  );
}
