import { BarChart3, FileCheck2, TriangleAlert } from "lucide-react";

export default function AnalysisSection({ summary, status, eda }) {
  const ready = summary?.preparation_status === "ready_for_modeling";
  const targetStatus = summary?.verified_binary_target
    ? "Verified binary classes"
    : summary?.target_available
      ? "Target present; binary classes not verified"
      : "No explicit target";
  return <section className="mt-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"><div className="mb-5 flex items-center gap-3"><BarChart3 className="text-sky-700" /><div><h2 className="text-xl font-semibold text-slate-900">Data analysis</h2><p className="text-sm text-slate-500">Computed from the Phase 2 preprocessing pipeline</p></div></div><div className="grid gap-3 sm:grid-cols-3"><Metric label="Raw observations" value={summary?.raw_record_count ?? 0} /><Metric label="Processed observations" value={summary?.processed_record_count ?? 0} /><Metric label="Flood target" value={targetStatus} /></div><div className="mt-5 grid gap-5 md:grid-cols-2"><div><h3 className="font-semibold text-slate-800">Available features</h3><p className="mt-2 text-sm text-slate-600">{summary?.available_features?.join(", ") || "None identified."}</p><p className="mt-2 text-xs text-slate-500">Model-ready: {summary?.model_dataset_ready ? "Yes" : "No"}</p></div><div><h3 className="font-semibold text-slate-800">Preparation status</h3><p className="mt-2 flex items-center gap-2 text-sm text-slate-600">{ready ? <FileCheck2 className="text-emerald-600" /> : <TriangleAlert className="text-amber-600" />}{summary?.preparation_status || "not_run"}</p></div></div>{status?.stale_outputs_not_used_for_training?.length ? <div className="mt-5 rounded-lg bg-slate-100 p-3 text-sm text-slate-700"><strong>Stale derived files ignored:</strong> {status.stale_outputs_not_used_for_training.join(", ")}</div> : null}{status?.data_quality_warnings?.length ? <div className="mt-5 rounded-lg bg-amber-50 p-3 text-sm text-amber-800"><strong>Warnings:</strong> {status.data_quality_warnings.join(" ")}</div> : null}<p className="mt-5 text-sm text-slate-500">EDA status: {eda?.status || "not_run"} · Charts generated: {eda?.charts?.length || 0}</p></section>;
}

function Metric({ label, value }) {
  return <div className="rounded-lg bg-slate-50 p-4"><p className="text-xs uppercase tracking-wide text-slate-500">{label}</p><p className="mt-1 text-2xl font-bold text-slate-900">{value}</p></div>;
}
