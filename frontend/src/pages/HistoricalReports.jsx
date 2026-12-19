import { useEffect, useState } from "react";
import { Download, History } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getHistoricalFloods } from "../services/api";

const API_BASE =
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL ||
  (typeof window !== "undefined" && !["localhost", "127.0.0.1"].includes(window.location.hostname)
    ? "https://flood-prediction-and-gis.onrender.com"
    : "http://127.0.0.1:5000");

export default function HistoricalReports() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getHistoricalFloods()
      .then((r) => setData(r.data))
      .catch(() => setData({ available: false }))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">
            Historical Flood Analysis &amp; Reports
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Verified historical flood inventory and downloadable prediction reports.
          </p>
        </div>

        <a
          href={`${API_BASE}/api/reports/csv`}
          className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-700"
        >
          <Download className="h-4 w-4" />
          Export Predictions CSV
        </a>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h3 className="mb-4 flex items-center gap-2 font-semibold text-slate-900">
          <History className="h-5 w-5 text-blue-600" />
          Year-wise Historical Flood Events
          {data?.source && (
            <span className="text-xs font-normal text-slate-400">
              (Source: {data.source})
            </span>
          )}
        </h3>

        {loading ? (
          <p className="text-sm text-slate-500">Loading historical data...</p>
        ) : !data?.available || !data?.yearly_counts?.length ? (
          <p className="text-sm text-slate-500">
            No historical flood inventory data available.
          </p>
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.yearly_counts}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="year" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="events" fill="#2563eb" name="Flood Events" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  );
}
