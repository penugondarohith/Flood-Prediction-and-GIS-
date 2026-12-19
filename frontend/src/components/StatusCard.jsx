import { CheckCircle2, CircleOff } from "lucide-react";
export default function StatusCard({ connected, loading }) {
  const label = loading ? "Checking backend…" : connected ? "Backend Connected" : "Backend Disconnected";
  const cardClass = connected ? "border-emerald-200 bg-emerald-50" : "border-rose-200 bg-rose-50";
  return <div className={"flex items-center gap-3 rounded-xl border p-4 " + cardClass}>{connected ? <CheckCircle2 className="text-emerald-600" /> : <CircleOff className="text-rose-600" />}<div><p className="font-semibold text-slate-900">{label}</p><p className="text-sm text-slate-600">{loading ? "Contacting Flask API" : connected ? "Health endpoint responded successfully." : "Start Flask on port 5000 to connect."}</p></div></div>;
}
