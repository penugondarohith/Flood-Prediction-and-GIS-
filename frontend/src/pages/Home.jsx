import { useEffect, useState } from "react";
import { AlertCircle, Database, MapPinned } from "lucide-react";
import { getDataStatus, getDataSummary, getDatasets, getEda, getHealth } from "../services/api";
import StatusCard from "../components/StatusCard";
import AnalysisSection from "../components/AnalysisSection";

export default function Home() {
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [datasets, setDatasets] = useState([]);
  const [summary, setSummary] = useState(null);
  const [dataStatus, setDataStatus] = useState(null);
  const [eda, setEda] = useState(null);
  const [apiError, setApiError] = useState("");
  const [dataError, setDataError] = useState("");
  useEffect(() => {
    Promise.all([getHealth(), getDatasets()])
      .then(([, response]) => {
        setConnected(true);
        setDatasets(response.data.datasets || []);
      })
      .catch((error) => {
        setConnected(false);
        setApiError(error.response?.data?.error || error.message || "Could not connect to the Flask API.");
      })
      .finally(() => setLoading(false));
    Promise.all([getDataSummary(), getDataStatus(), getEda()])
      .then(([summaryResponse, statusResponse, edaResponse]) => {
        setSummary(summaryResponse.data);
        setDataStatus(statusResponse.data);
        setEda(edaResponse.data);
      })
      .catch((error) => {
        setDataError(error.response?.data?.error || error.message || "Could not load preprocessing status.");
      });
  }, []);
  return <main className="mx-auto max-w-5xl px-6 py-10"><div className="mb-10 flex flex-col justify-between gap-6 md:flex-row md:items-end"><div><p className="mb-2 text-sm font-semibold uppercase tracking-wider text-sky-700">Phase 2 · Assam, India</p><h1 className="text-4xl font-bold tracking-tight text-slate-950">Flood Prediction &amp; GIS</h1><p className="mt-3 max-w-2xl text-slate-600">An educational flood susceptibility estimation prototype. This phase preprocesses verified observations and environmental data; it is not a real-time warning system.</p></div><MapPinned className="hidden h-16 w-16 text-sky-600 md:block" /></div><StatusCard connected={connected} loading={loading} /><section className="mt-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"><div className="mb-5 flex items-center gap-3"><Database className="text-sky-700" /><div><h2 className="text-xl font-semibold text-slate-900">Dataset availability</h2><p className="text-sm text-slate-500">Files currently detected in backend/data/raw</p></div></div>{apiError && <p className="mb-4 flex items-start gap-2 rounded-lg bg-red-50 p-3 text-sm text-red-700" role="alert"><AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />{apiError}</p>}{datasets.length ? <ul className="space-y-2">{datasets.map((dataset) => <li className="rounded-lg bg-slate-50 p-3 text-sm" key={dataset.relative_path}>{dataset.filename} <span className="text-slate-500">({dataset.size_bytes} bytes)</span></li>)}</ul> : <p className="rounded-lg bg-amber-50 p-4 text-sm text-amber-800">No dataset files have been downloaded yet. See docs/dataset_sources.md for official download instructions.</p>}</section>{dataError && <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700" role="alert">{dataError}</p>}<AnalysisSection summary={summary} status={dataStatus} eda={eda} /></main>;
}
