import { useEffect, useState } from "react";
import { RefreshCw, Search } from "lucide-react";
import { getPredictionHistory } from "../services/api";

export default function PredictionHistory() {
  const [history, setHistory] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchHistory = () => {
    setLoading(true);
    setError("");
    getPredictionHistory()
      .then((res) => setHistory(res.data?.history || []))
      .catch((err) =>
        setError(
          err.response?.data?.error || "Failed to load prediction history."
        )
      )
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchHistory();
  }, []);

  const filtered = history.filter((item) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      String(item.id).includes(q) ||
      String(item.predicted_label || "").toLowerCase().includes(q) ||
      String(item.land_cover || "").toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">
            Prediction History
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Locally persisted SQLite log of flood predictions.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search ID, label, land cover..."
              className="rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-1.5 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>
          <button
            onClick={fetchHistory}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">
            Loading prediction history...
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No prediction records found.
          </div>
        ) : (
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3">ID</th>
                <th className="px-4 py-3">Date &amp; Time</th>
                <th className="px-4 py-3">Coords</th>
                <th className="px-4 py-3">Rainfall</th>
                <th className="px-4 py-3">Elevation</th>
                <th className="px-4 py-3">Slope</th>
                <th className="px-4 py-3">River Dist</th>
                <th className="px-4 py-3">Prediction</th>
                <th className="px-4 py-3">Probability</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((row) => (
                <tr key={row.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-900">
                    #{row.id}
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {new Date(row.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {row.latitude != null && row.longitude != null
                      ? `${row.latitude}, ${row.longitude}`
                      : "—"}
                  </td>
                  <td className="px-4 py-3">{row.rainfall} mm</td>
                  <td className="px-4 py-3">{row.elevation} m</td>
                  <td className="px-4 py-3">{row.slope}°</td>
                  <td className="px-4 py-3">{row.river_distance} m</td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        row.predicted_class === 1
                          ? "bg-red-100 text-red-700"
                          : "bg-emerald-100 text-emerald-700"
                      }`}
                    >
                      {row.predicted_label}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    {row.flood_probability !== null
                      ? `${(row.flood_probability * 100).toFixed(1)}%`
                      : "N/A"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
