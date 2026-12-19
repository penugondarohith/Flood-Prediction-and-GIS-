import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { getFeatureImportance, getModelMetrics, getModelStatus } from "../services/api";

export default function Models() {
  const [status, setStatus] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [importance, setImportance] = useState(null);
  useEffect(() => {
    Promise.all([getModelStatus(), getModelMetrics(), getFeatureImportance()])
      .then(([statusResponse, metricsResponse, importanceResponse]) => {
        setStatus(statusResponse.data); setMetrics(metricsResponse.data); setImportance(importanceResponse.data);
      }).catch(() => {});
  }, []);
  const trained = status?.models_trained;
  const chartData = importance?.features?.map((feature) => ({ feature, importance: importance.importance[feature] })) || [];
  const modelColumns = [["Logistic Regression", "logistic_regression"], ["Decision Tree", "decision_tree"], ["Random Forest", "random_forest"], ["XGBoost", "xgboost"]];
  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <h1 className="text-3xl font-bold text-slate-950">Machine Learning Models</h1>
      <p className="mt-2 text-slate-600">Actual Phase 3 model status and evaluation results.</p>
      {!trained ? (
        <div className="mt-8 rounded-xl border border-amber-200 bg-amber-50 p-5 text-amber-900">
          <p className="font-semibold">Model training is blocked</p>
          <p className="mt-1 text-sm">{status?.reason || "No model-ready dataset is available."}</p>
          <p className="mt-3 text-xs">
            Required: an explicit binary flood target; matched rainfall, elevation, slope and river-distance features;
            and valid latitude/longitude coordinates.
          </p>
        </div>
      ) : (
        <>
          <div className="mt-8 grid gap-4 md:grid-cols-3">
            <Metric label="Status" value={status.training_status} />
            <Metric label="Best model" value={status.best_model} />
            <Metric label="Models" value={status.available_models.length} />
          </div>
          <section className="mt-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-xl font-semibold">Model performance</h2>
            <div className="mt-4 overflow-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b">
                    <th className="p-2">Metric</th>
                    {modelColumns.map(([label]) => <th className="p-2" key={label}>{label}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {["accuracy", "precision", "recall", "f1_score", "roc_auc"].map((metric) => (
                    <tr className="border-b" key={metric}>
                      <td className="p-2 font-medium">{metric}</td>
                      {modelColumns.map(([, key]) => (
                        <td className="p-2" key={key}>{formatMetric(metrics[key]?.[metric])}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className="mt-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-xl font-semibold">Random Forest feature importance</h2>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis type="number" />
                  <YAxis dataKey="feature" type="category" width={120} />
                  <Tooltip />
                  <Bar dataKey="importance" fill="#0284c7" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
        </>
      )}
    </main>
  );
}

function Metric({ label, value }) { return <div className="rounded-lg bg-slate-50 p-4"><p className="text-xs uppercase text-slate-500">{label}</p><p className="mt-1 text-xl font-bold">{value}</p></div>; }
function formatMetric(value) { return value === null || value === undefined ? "Unavailable" : Number(value).toFixed(4); }
