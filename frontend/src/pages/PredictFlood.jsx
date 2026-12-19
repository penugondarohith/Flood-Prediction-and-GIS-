import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Droplets, Loader2 } from "lucide-react";
import { getModelStatus, predictFlood } from "../services/api";

const INITIAL_FORM = {
  rainfall: "",
  elevation: "",
  slope: "",
  river_distance: "",
  land_cover: "",
  latitude: "",
  longitude: "",
};

export default function PredictFlood() {
  const [form, setForm] = useState(INITIAL_FORM);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [modelStatus, setModelStatus] = useState(null);
  const [statusError, setStatusError] = useState("");
  const [checkingStatus, setCheckingStatus] = useState(true);

  useEffect(() => {
    getModelStatus()
      .then((response) => setModelStatus(response.data))
      .catch((err) => setStatusError(
        err.response?.data?.error || err.message || "Could not check trained model status."
      ))
      .finally(() => setCheckingStatus(false));
  }, []);

  const modelReady = modelStatus?.models_trained === true;
  const missingRequirements = modelStatus?.missing_requirements?.length
    ? modelStatus.missing_requirements
    : [
        "Verified binary flood labels with real flood (1) and confirmed non-flood (0) observations.",
        "Matched rainfall, elevation, slope, river-distance, and land-cover features.",
        "Valid latitude and longitude coordinates for training records.",
      ];

  const handleChange = (e) => {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!modelReady) {
      setError("Prediction is unavailable because no trained Phase 3 model exists.");
      return;
    }
    setError("");
    setResult(null);

    const required = ["rainfall", "elevation", "slope", "river_distance"];
    for (const key of required) {
      if (form[key] === "" || Number.isNaN(Number(form[key]))) {
        setError(`Please enter a valid number for ${key.replace("_", " ")}.`);
        return;
      }
    }

    setLoading(true);
    try {
      const payload = {
        rainfall: Number(form.rainfall),
        elevation: Number(form.elevation),
        slope: Number(form.slope),
        river_distance: Number(form.river_distance),
        land_cover: form.land_cover.trim() || null,
        latitude: form.latitude !== "" ? Number(form.latitude) : null,
        longitude: form.longitude !== "" ? Number(form.longitude) : null,
      };
      const res = await predictFlood(payload);
      setResult(res.data);
    } catch (err) {
      const apiError = err.response?.data?.error;
      setError(
        err.response?.status === 503
          ? `${apiError || "No trained model is available."} Run Phase 2 preprocessing and Phase 3 training in the backend first.`
          : apiError ||
            "Prediction failed. Ensure the backend and Phase 3 model are available."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Flood Prediction</h2>
        <p className="mt-1 text-sm text-slate-500">
          Submit environmental measurements to a verified trained Phase 3 model.
        </p>
      </div>

      {checkingStatus && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-600" role="status">
          Checking whether a trained model is available...
        </div>
      )}

      {statusError && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-700" role="alert">
          <p className="font-semibold">Unable to check model availability</p>
          <p className="mt-1">{statusError}</p>
          <p className="mt-2">Refresh the page after the backend is available. Prediction remains disabled until model status can be verified.</p>
        </div>
      )}

      {!checkingStatus && !statusError && !modelReady && (
        <section className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900" role="status">
          <h3 className="font-semibold">Flood prediction is not available yet</h3>
          <p className="mt-1">
            {modelStatus?.reason || "Phase 3 has not produced a trained model."}
          </p>
          <h4 className="mt-4 font-semibold">Required before predictions can run</h4>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {missingRequirements.map((requirement) => <li key={requirement}>{requirement}</li>)}
          </ul>
          <p className="mt-4 text-xs">
            Once a validated dataset is available, run <code>python -m src.run_preprocessing</code> and then{" "}
            <code>python -m src.train_models</code> from the backend directory.
          </p>
        </section>
      )}

      {modelReady && <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5"
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Rainfall (mm/day) *
            </label>
            <input
              type="number"
              step="any"
              name="rainfall"
              value={form.rainfall}
              onChange={handleChange}
              placeholder="e.g. 120.5"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Elevation (meters) *
            </label>
            <input
              type="number"
              step="any"
              name="elevation"
              value={form.elevation}
              onChange={handleChange}
              placeholder="e.g. 54.0"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Slope (degrees) *
            </label>
            <input
              type="number"
              step="any"
              name="slope"
              value={form.slope}
              onChange={handleChange}
              placeholder="e.g. 2.5"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Distance from Nearest River (meters) *
            </label>
            <input
              type="number"
              step="any"
              name="river_distance"
              value={form.river_distance}
              onChange={handleChange}
              placeholder="e.g. 350"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Land-Cover Category (optional)
            </label>
            <input
              type="text"
              name="land_cover"
              value={form.land_cover}
              onChange={handleChange}
              placeholder="e.g. Cropland, Built-up, Forest"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Latitude (optional)
              </label>
              <input
                type="number"
                step="any"
                name="latitude"
                value={form.latitude}
                onChange={handleChange}
                placeholder="26.14"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Longitude (optional)
              </label>
              <input
                type="number"
                step="any"
                name="longitude"
                value={form.longitude}
                onChange={handleChange}
                placeholder="91.73"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Droplets className="h-4 w-4" />
          )}
          {loading ? "Running Prediction..." : "Predict Flood"}
        </button>
      </form>}

      {error && (
        <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />
          <div>
            <p className="font-semibold">Prediction Unavailable</p>
            <p className="mt-0.5 text-xs">{error}</p>
          </div>
        </div>
      )}

      {result && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-bold text-slate-900">
              Prediction Result
            </h3>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
                result.predicted_class === 1
                  ? "bg-red-100 text-red-700"
                  : "bg-emerald-100 text-emerald-700"
              }`}
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              {result.predicted_label}
            </span>
          </div>

          <div className="grid gap-4 text-sm sm:grid-cols-3">
            <div className="rounded-lg bg-slate-50 p-3">
              <span className="text-xs text-slate-500">Flood Probability</span>
              <p className="mt-1 text-lg font-bold text-slate-900">
                {result.flood_probability !== null
                  ? `${(result.flood_probability * 100).toFixed(2)}%`
                  : "Not supported by model"}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 p-3">
              <span className="text-xs text-slate-500">Risk Category</span>
              <p className="mt-1 text-lg font-bold text-slate-900">
                {result.risk_category || "Not calibrated"}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 p-3">
              <span className="text-xs text-slate-500">Model Used</span>
              <p className="mt-1 text-lg font-bold text-slate-900">
                {result.model_used}
              </p>
            </div>
          </div>

          <p className="text-xs text-slate-500">
            {result.model_used?.includes("Fallback")
              ? "Fallback mode: this is a transparent rule-based susceptibility estimate, not a trained or calibrated ML prediction."
              : "Note: Predicted probability reflects raw model output and is not a calibrated risk score unless validated thresholds are configured."}
          </p>
        </div>
      )}
    </div>
  );
}
