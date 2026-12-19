import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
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
          Distributions, environmental relationships, and model feature importance.
        </p>
      </div>

      {!data?.geojson_available && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">Limited Analytical Data</p>
            <p className="mt-0.5 text-xs">
              Geospatial prediction data is not yet available. Charts will
              populate automatically once Phase 3 outputs are generated.
            </p>
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <ChartCard
          title="Flood vs Non-Flood Distribution"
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
          title="Flood-Risk Category Distribution"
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

        <ChartCard
          title="Rainfall vs Flood Probability (%)"
          empty={!data?.rainfall_vs_probability?.length}
        >
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="rainfall" name="Rainfall (mm/day)" />
              <YAxis dataKey="probability" name="Probability (%)" />
              <Tooltip cursor={{ strokeDasharray: "3 3" }} />
              <Scatter
                name="Locations"
                data={data?.rainfall_vs_probability || []}
                fill="#2563eb"
              />
            </ScatterChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Elevation vs Flood Probability (%)"
          empty={!data?.elevation_vs_probability?.length}
        >
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="elevation" name="Elevation (m)" />
              <YAxis dataKey="probability" name="Probability (%)" />
              <Tooltip cursor={{ strokeDasharray: "3 3" }} />
              <Scatter
                name="Locations"
                data={data?.elevation_vs_probability || []}
                fill="#16a34a"
              />
            </ScatterChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="River Distance vs Flood Probability (%)"
          empty={!data?.river_distance_vs_probability?.length}
        >
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="river_distance" name="River Distance (m)" />
              <YAxis dataKey="probability" name="Probability (%)" />
              <Tooltip cursor={{ strokeDasharray: "3 3" }} />
              <Scatter
                name="Locations"
                data={data?.river_distance_vs_probability || []}
                fill="#dc2626"
              />
            </ScatterChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Model Feature Importance"
          empty={!data?.feature_importance?.length}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data?.feature_importance || []} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" />
              <YAxis dataKey="feature" type="category" width={110} />
              <Tooltip />
              <Bar dataKey="importance" fill="#0f172a" name="Importance" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>
    </div>
  );
}
