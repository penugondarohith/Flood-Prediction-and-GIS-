import { useEffect, useState } from "react";
import { AlertTriangle, Cpu, Database } from "lucide-react";
import { getModelInfo } from "../services/api";

export default function ModelInfo() {
  const [info, setInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    getModelInfo()
      .then((res) => setInfo(res.data))
      .catch((err) =>
        setError(err.response?.data?.error || "Failed to load model info.")
      )
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center text-slate-500">
        Loading model information...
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

  const metricsEntries = Object.entries(info?.metrics || {});

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">
          About &amp; Model Information
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Dataset provenance, Phase 3 model status, evaluation metrics, and limitations.
        </p>
      </div>

      {info?.training_status !== "trained" && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">
              Model Training{" "}
              {info?.training_status === "blocked"
                ? "Blocked"
                : info?.training_status || "Unknown"}
            </p>
            <p className="mt-0.5 text-xs">{info?.reason}</p>
            {info?.missing_requirements?.length > 0 && (
              <ul className="mt-2 list-disc pl-5 text-xs space-y-1">
                {info.missing_requirements.map((item, idx) => <li key={idx}>{item}</li>)}
              </ul>
            )}
          </div>
        </div>
      )}

      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-slate-900">
            <Cpu className="h-5 w-5 text-blue-600" />
            <h3 className="font-semibold">Model Details</h3>
          </div>
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-slate-500">Selected Model</dt>
              <dd className="font-medium text-slate-900">
                {info?.model_name || "Not trained"}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Training Records</dt>
              <dd className="font-medium text-slate-900">
                {info?.training_records ?? 0}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Last Updated</dt>
              <dd className="font-medium text-slate-900">
                {info?.last_updated || "N/A"}
              </dd>
            </div>
          </dl>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-slate-900">
            <Database className="h-5 w-5 text-blue-600" />
            <h3 className="font-semibold">Environmental Datasets</h3>
          </div>
          {info?.datasets?.length ? (
            <ul className="list-disc pl-5 text-sm text-slate-700 space-y-1">
              {info.datasets.map((ds, i) => (
                <li key={i}>{ds}</li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-500">
              No processed dataset metadata found. Raw sources include NASA POWER,
              HydroRIVERS, ESA WorldCover, and India Flood Inventory.
            </p>
          )}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-3">
        <h3 className="font-semibold text-slate-900">Evaluation Metrics</h3>
        {metricsEntries.length ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {metricsEntries.map(([modelName, vals]) => (
              <div key={modelName} className="rounded-lg bg-slate-50 p-4 text-sm">
                <p className="font-semibold text-slate-900">{modelName}</p>
                <pre className="mt-2 whitespace-pre-wrap text-xs text-slate-600">
                  {JSON.stringify(vals, null, 2)}
                </pre>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-500">
            No evaluation metrics available yet. Run Phase 3 model training to
            populate genuine metrics.
          </p>
        )}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-2">
        <h3 className="font-semibold text-slate-900">Model Limitations</h3>
        <ul className="list-disc pl-5 text-sm text-slate-600 space-y-1">
          {(info?.limitations || []).map((item, idx) => (
            <li key={idx}>{item}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
