import { useEffect, useState } from "react";
import { Bell, Check, CloudRain, MapPin, Search, Thermometer } from "lucide-react";
import {
  acknowledgeAlert,
  getAlertPreferences,
  getAlerts,
  getNotifications,
  getWeather,
  saveAlertPreferences,
  searchLocations,
} from "../services/api";

export default function MonitoringAlerts() {
  const [query, setQuery] = useState("Guwahati");
  const [locations, setLocations] = useState([]);
  const [weather, setWeather] = useState(null);
  const [weatherErr, setWeatherErr] = useState("");
  const [alerts, setAlerts] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [prefs, setPrefs] = useState({
    in_app_enabled: true,
    email_enabled: false,
    email_address: "",
    min_risk_level: "High",
  });
  const [prefsSaved, setPrefsSaved] = useState(false);

  const loadAll = () => {
    getAlerts().then((r) => setAlerts(r.data?.alerts || [])).catch(() => {});
    getNotifications().then((r) => setNotifications(r.data?.notifications || [])).catch(() => {});
    getAlertPreferences()
      .then((r) =>
        setPrefs({
          in_app_enabled: Boolean(r.data?.in_app_enabled),
          email_enabled: Boolean(r.data?.email_enabled),
          email_address: r.data?.email_address || "",
          min_risk_level: r.data?.min_risk_level || "High",
        })
      )
      .catch(() => {});
  };

  useEffect(() => {
    loadAll();
    handleWeatherFetch(26.1445, 91.7362);
  }, []);

  const handleWeatherFetch = (lat, lon) => {
    setWeatherErr("");
    getWeather(lat, lon)
      .then((r) => setWeather(r.data))
      .catch((err) =>
        setWeatherErr(err.response?.data?.error || "Weather API unavailable.")
      );
  };

  const handleSearch = (e) => {
    e.preventDefault();
    if (query.trim().length < 2) return;
    searchLocations(query)
      .then((r) => setLocations(r.data?.results || []))
      .catch(() => setLocations([]));
  };

  const handleAck = async (id) => {
    await acknowledgeAlert(id);
    loadAll();
  };

  const handleSavePrefs = async (e) => {
    e.preventDefault();
    await saveAlertPreferences(prefs);
    setPrefsSaved(true);
    setTimeout(() => setPrefsSaved(false), 2500);
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">
          Live Monitoring &amp; Early Warning Alerts
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Open-Meteo weather observations, location search, and model-generated alerts.
        </p>
      </div>

      {/* Weather & Location Search */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <form onSubmit={handleSearch} className="flex flex-wrap gap-2">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search city or district..."
              className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Search Location
          </button>
        </form>

        {locations.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {locations.map((loc, idx) => (
              <button
                key={idx}
                onClick={() => handleWeatherFetch(loc.latitude, loc.longitude)}
                className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-700 hover:bg-blue-50"
              >
                <MapPin className="h-3 w-3 text-blue-600" />
                {loc.name}, {loc.country}
              </button>
            ))}
          </div>
        )}

        {weatherErr && (
          <p className="text-sm text-red-600">{weatherErr}</p>
        )}

        {weather?.available && (
          <div className="grid gap-4 sm:grid-cols-4 rounded-lg bg-slate-50 p-4 text-sm">
            <div>
              <span className="text-xs text-slate-500">Temperature</span>
              <p className="mt-1 flex items-center gap-1 font-bold text-slate-900">
                <Thermometer className="h-4 w-4 text-amber-500" />
                {weather.temperature_c} °C
              </p>
            </div>
            <div>
              <span className="text-xs text-slate-500">Humidity</span>
              <p className="mt-1 font-bold text-slate-900">
                {weather.relative_humidity_pct}%
              </p>
            </div>
            <div>
              <span className="text-xs text-slate-500">Daily Rain Sum</span>
              <p className="mt-1 flex items-center gap-1 font-bold text-slate-900">
                <CloudRain className="h-4 w-4 text-blue-600" />
                {weather.daily_rain_sum_mm ?? 0} mm
              </p>
            </div>
            <div>
              <span className="text-xs text-slate-500">Observation Time</span>
              <p className="mt-1 text-xs font-medium text-slate-700">
                {weather.timestamp} ({weather.source})
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Early Warning Alerts */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <Bell className="h-5 w-5 text-red-600" />
            Model-Generated Flood Alerts
          </h3>
          <span className="text-xs text-slate-400">
            Not official government warnings
          </span>
        </div>

        {alerts.length === 0 ? (
          <p className="text-sm text-slate-500">No alerts generated yet.</p>
        ) : (
          <div className="space-y-2">
            {alerts.map((a) => (
              <div
                key={a.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-3 text-sm"
              >
                <div>
                  <span className="font-semibold text-slate-900">
                    [{a.risk_level}] {a.location_name}
                  </span>
                  <p className="text-xs text-slate-600">{a.explanation}</p>
                </div>
                {a.acknowledged ? (
                  <span className="text-xs font-medium text-emerald-600">
                    Acknowledged
                  </span>
                ) : (
                  <button
                    onClick={() => handleAck(a.id)}
                    className="inline-flex items-center gap-1 rounded bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-700"
                  >
                    <Check className="h-3 w-3" /> Acknowledge
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Alert Preferences */}
      <form
        onSubmit={handleSavePrefs}
        className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4"
      >
        <h3 className="font-semibold text-slate-900">Alert Preferences</h3>
        <div className="flex flex-wrap gap-6 text-sm">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={prefs.in_app_enabled}
              onChange={(e) =>
                setPrefs((p) => ({ ...p, in_app_enabled: e.target.checked }))
              }
            />
            In-App Notifications
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={prefs.email_enabled}
              onChange={(e) =>
                setPrefs((p) => ({ ...p, email_enabled: e.target.checked }))
              }
            />
            Email Notifications
          </label>
          <select
            value={prefs.min_risk_level}
            onChange={(e) =>
              setPrefs((p) => ({ ...p, min_risk_level: e.target.value }))
            }
            className="rounded border border-slate-300 px-2 py-1 text-sm"
          >
            <option value="Moderate">Moderate+</option>
            <option value="High">High+</option>
            <option value="Critical">Critical Only</option>
          </select>
        </div>
        <div className="flex items-center gap-3">
          <button
            type="submit"
            className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
          >
            Save Preferences
          </button>
          {prefsSaved && (
            <span className="text-xs text-emerald-600">Preferences saved.</span>
          )}
        </div>
        {notifications.length > 0 && (
          <p className="text-xs text-slate-500">
            Recent notifications delivered: {notifications.length}
          </p>
        )}
      </form>
    </div>
  );
}
