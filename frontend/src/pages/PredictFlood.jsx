import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Droplets, Loader2 } from "lucide-react";
import {
  getIndiaPredictionStatus,
  predictFlood,
  validateIndiaPredictionLocation,
} from "../services/api";

const INITIAL_FORM = {
  rainfall: "",
  elevation: "",
  slope: "",
  river_distance: "",
  land_cover: "",
  latitude: "",
  longitude: "",
};

const LAND_COVER_CLASSES = [
  ["10", "Tree cover"],
  ["20", "Shrubland"],
  ["30", "Grassland"],
  ["40", "Cropland"],
  ["50", "Built-up"],
  ["60", "Bare / sparse vegetation"],
  ["70", "Snow and ice"],
  ["80", "Permanent water bodies"],
  ["90", "Herbaceous wetland"],
  ["95", "Mangroves"],
  ["100", "Moss and lichen"],
];

export default function PredictFlood() {
  const [form, setForm] = useState(INITIAL_FORM);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [predictionStatus, setPredictionStatus] = useState(null);
  const [statusError, setStatusError] = useState("");
  const [checkingStatus, setCheckingStatus] = useState(true);
  const [location, setLocation] = useState({ latitude: "", longitude: "" });
  const [locationResult, setLocationResult] = useState(null);
  const [checkingLocation, setCheckingLocation] = useState(false);

  useEffect(() => {
    getIndiaPredictionStatus()
      .then((response) => setPredictionStatus(response.data))
      .catch((err) => setStatusError(
        err.response?.data?.error || err.message || "Could not check India prediction readiness."
      ))
      .finally(() => setCheckingStatus(false));
  }, []);

  const modelReady = predictionStatus?.available === true;
  const missingRequirements = predictionStatus?.missing_requirements || [];
  const statusHeading = predictionStatus?.training_status === "trained"
    ? "India-wide model ready"
    : "India-wide model is not available";

  const handleChange = (e) => {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleLocationCheck = async (e) => {
    e.preventDefault();
    setLocationResult(null);
    setCheckingLocation(true);
    try {
      const response = await validateIndiaPredictionLocation(
        Number(location.latitude),
        Number(location.longitude)
      );
      setLocationResult(response.data);
    } catch (err) {
      setLocationResult({
        valid: false,
        error: err.response?.data?.error || "India boundary validation is unavailable.",
      });
    } finally {
      setCheckingLocation(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!modelReady) {
      setError("Prediction is unavailable because no trained Phase 3 model exists.");
      return;
    }
    setError("");
    setResult(null);

    const required = ["rainfall", "elevation", "slope", "river_distance", "land_cover"];
    for (const key of required) {
      if (form[key] === "" || (key !== "land_cover" && Number.isNaN(Number(form[key])))) {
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
        land_cover: Number(form.land_cover),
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
          Submit environmental measurements to a trained Phase 3 model. Outputs are model estimates, not verified flood observations.
        </p>
      </div>

      {checkingStatus && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-600" role="status">
          Checking whether a trained model is available...
        </div>
      )}

      {statusError && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-700" role="alert">
          <p className="font-semibold">Unable to check India prediction readiness</p>
          <p className="mt-1">{statusError}</p>
          <p className="mt-2">Refresh the page after the backend is available. Location validation and prediction remain disabled until module status can be verified.</p>
        </div>
      )}

      {!checkingStatus && !statusError && !modelReady && (
        <section className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900" role="status">
          <h3 className="font-semibold">{statusHeading}</h3>
          <p className="mt-1">{predictionStatus?.reason}</p>
          {predictionStatus?.boundary_available === false && (
            <p className="mt-2">India district boundary data is not available; location checks are disabled.</p>
          )}
          <h4 className="mt-4 font-semibold">Required before predictions can run</h4>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {missingRequirements.map((requirement) => <li key={requirement}>{requirement}</li>)}
          </ul>
        </section>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div>
          <h3 className="font-semibold text-slate-900">India Location Check</h3>
          <p className="mt-1 text-xs text-slate-500">
            Checks coordinates against the mapped Indian district boundaries. This does not produce a flood-risk prediction.
          </p>
        </div>
        <form onSubmit={handleLocationCheck} className="flex flex-wrap items-end gap-3">
          <label className="text-xs font-semibold text-slate-700">
            Latitude
            <input
              type="number"
              step="any"
              required
              value={location.latitude}
              onChange={(e) => setLocation((previous) => ({ ...previous, latitude: e.target.value }))}
              className="mt-1 block w-36 rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
            />
          </label>
          <label className="text-xs font-semibold text-slate-700">
            Longitude
            <input
              type="number"
              step="any"
              required
              value={location.longitude}
              onChange={(e) => setLocation((previous) => ({ ...previous, longitude: e.target.value }))}
              className="mt-1 block w-36 rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
            />
          </label>
          <button
            type="submit"
            disabled={checkingLocation || checkingStatus || statusError !== "" || predictionStatus?.boundary_available !== true}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            {checkingLocation ? "Checking..." : "Check India Location"}
          </button>
        </form>
        {locationResult && (
          <p className={`text-sm ${locationResult.valid ? "text-emerald-700" : "text-amber-800"}`} role="status">
            {locationResult.valid
              ? "Location is within the mapped India district boundaries."
              : locationResult.error || "Location is outside the mapped India district boundaries."}
          </p>
        )}
      </section>

      {modelReady && <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5"
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Rainfall (mm/day) *
            </label>
            <p className="mt-1 text-xs text-slate-500">
              Required user-supplied input; unavailable weather is never replaced with zero.
            </p>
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
              Land-Cover Category *
            </label>
            <select
              name="land_cover"
              value={form.land_cover}
              onChange={handleChange}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
            >
              <option value="">Select ESA WorldCover class</option>
              {LAND_COVER_CLASSES.map(([code, label]) => (
                <option key={code} value={code}>{code} — {label}</option>
              ))}
            </select>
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
              {result.flood_probability !== null && (
                <div
                  className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200"
                  role="meter"
                  aria-label="Flood probability"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={Math.round(result.flood_probability * 100)}
                >
                  <div
                    className="h-full rounded-full bg-blue-600"
                    style={{ width: `${Math.min(100, Math.max(0, result.flood_probability * 100))}%` }}
                  />
                </div>
              )}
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
            Model estimate based on the submitted inputs, not a verified flood observation or official warning. Probability is not a calibrated risk score unless validated thresholds are configured.
          </p>
        </div>
      )}
    </div>
  );
}
