import { useEffect, useRef, useState } from "react";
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

const DIRECT_WEATHER_CACHE_TTL = 15 * 60 * 1000;

async function fetchDirectOpenMeteo(lat, lon) {
  const cacheKey = `weather:${lat.toFixed(4)},${lon.toFixed(4)}`;
  try {
    const cached = JSON.parse(localStorage.getItem(cacheKey));
    if (cached?.retrievedAt && Date.now() - cached.retrievedAt < DIRECT_WEATHER_CACHE_TTL) {
      return { ...cached.response, cached: true, stale: false, live: false };
    }
  } catch {}

  const params = new URLSearchParams({
    latitude: String(lat), longitude: String(lon),
    current: "temperature_2m,relative_humidity_2m,rain,precipitation,weather_code",
    daily: "precipitation_sum,rain_sum", timezone: "auto", forecast_days: "1",
  });
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(`https://api.open-meteo.com/v1/forecast?${params}`, { signal: controller.signal });
    if (!response.ok) throw new Error(`Open-Meteo unavailable (${response.status})`);
    const data = await response.json();
    const current = data.current || {};
    const daily = data.daily || {};
    const result = {
      available: true, source: "Open-Meteo", live: true, cached: false, stale: false,
      latitude: data.latitude, longitude: data.longitude, timestamp: current.time,
      last_updated: new Date().toISOString(), temperature_c: current.temperature_2m,
      relative_humidity_pct: current.relative_humidity_2m,
      current_rain_mm: current.rain, current_precipitation_mm: current.precipitation,
      daily_rain_sum_mm: Array.isArray(daily.rain_sum) ? daily.rain_sum[0] : daily.rain_sum,
      daily_precipitation_sum_mm: Array.isArray(daily.precipitation_sum) ? daily.precipitation_sum[0] : daily.precipitation_sum,
      weather_code: current.weather_code,
      note: "Daily rainfall sum is a forecast value; it is not ground observation.",
    };
    localStorage.setItem(cacheKey, JSON.stringify({ retrievedAt: Date.now(), response: result }));
    return result;
  } finally {
    clearTimeout(timer);
  }
}

export default function MonitoringAlerts() {
  const [query, setQuery] = useState("Hyderabad");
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
  const [loadingWeather, setLoadingWeather] = useState(false);
  const [loadingLocations, setLoadingLocations] = useState(false);
  const [weatherLoading, setWeatherLoading] = useState(true);
  const [searchLoading, setSearchLoading] = useState(false);

  const weatherRequestRef = useRef(null);
  const searchRequestRef = useRef(false);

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
    handleWeatherFetch(17.38405, 78.45636);
  }, []);

  const handleWeatherFetch = (lat, lon, forceRefresh = false) => {
    const requestKey = `${Number(lat).toFixed(4)},${Number(lon).toFixed(4)}`;
    if (!forceRefresh && weatherRequestRef.current === requestKey) return;
    weatherRequestRef.current = requestKey;
    setWeatherLoading(true);
    setWeatherErr("");
    getWeather(lat, lon, forceRefresh)
      .then((r) => setWeather(r.data))
      .catch(async (err) => {
        try {
          fetchDirectOpenMeteo(Number(lat), Number(lon))
            .then((direct) => {
              setWeather(direct);
              setWeatherErr("");
              setWeatherLoading(false);
            })
            .catch(() => {});
        } catch {
          const data = err.response?.data;
          setWeatherErr(data?.error || "Weather API unavailable. No cached weather observation is available.");
        }
      })
      .finally(() => {
        weatherRequestRef.current = null;
        setWeatherLoading(false);
      });
  };

  const handleSearch = (e) => {
    e?.preventDefault();
    if (query.trim().length < 2 || searchRequestRef.current) return;
    searchRequestRef.current = true;
    setSearchLoading(true);
    searchLocations(query)
      .then((r) => setLocations(r.data?.results || []))
      .catch((err) => {
        setLocations([]);
        setWeatherErr(err.response?.data?.error || "Location search unavailable.");
      })
      .finally(() => {
        searchRequestRef.current = false;
        setSearchLoading(false);
      });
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

  useEffect(() => {
    if (query.trim().length < 2) return;
    const timer = setTimeout(() => handleSearch(), 600);
    return () => clearTimeout(timer);
  }, [query]);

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
            disabled={searchLoading}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {searchLoading ? "Searching..." : "Search Location"}
          </button>
        </form>

        {searchLoading ? (
          <p className="text-sm text-slate-500">Loading locations...</p>
        ) : locations.length > 0 ? (
          <div className="flex flex-wrap gap-2">
            {locations.map((loc, idx) => (
              <button
                key={idx}
                onClick={() => handleWeatherFetch(loc.latitude, loc.longitude)}
                disabled={weatherLoading}
                className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-700 hover:bg-blue-50 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <MapPin className="h-3 w-3 text-blue-600" />
                {loc.name}, {loc.country}
              </button>
            ))}
          </div>
        ) : (
          query.trim().length >= 2 && (
            <p className="text-sm text-slate-500">No locations found.</p>
          )
        )}

        {weatherLoading && (
          <p className="text-sm text-blue-600">Loading weather observation...</p>
        )}

        {weatherErr && (
          <p className="text-sm text-red-600">{weatherErr}</p>
        )}

        {weather?.stale && (
          <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
            Showing the last cached weather observation from {weather.last_updated || weather.timestamp || "an earlier update"}. It may be outdated.
          </p>
        )}

        {weather?.available ? (
          <div className="grid gap-4 sm:grid-cols-4 rounded-lg bg-slate-50 p-4 text-sm">
            <div>
              <span className="text-xs text-slate-500">Temperature</span>
              <p className="mt-1 flex items-center gap-1 font-bold text-slate-900">
                <Thermometer className="h-4 w-4 text-amber-500" />
                {weather.temperature_c != null ? `${weather.temperature_c} °C` : "N/A"}
              </p>
            </div>
            <div>
              <span className="text-xs text-slate-500">Humidity</span>
              <p className="mt-1 font-bold text-slate-900">
                {weather.relative_humidity_pct != null ? `${weather.relative_humidity_pct}%` : "N/A"}
              </p>
            </div>
            <div>
              <span className="text-xs text-slate-500">Daily Rain Sum</span>
              <p className="mt-1 flex items-center gap-1 font-bold text-slate-900">
                <CloudRain className="h-4 w-4 text-blue-600" />
                {weather.daily_rain_sum_mm != null ? `${weather.daily_rain_sum_mm} mm` : "N/A"}
              </p>
            </div>
            <div>
              <span className="text-xs text-slate-500">Observation Time</span>
              <p className="mt-1 text-xs font-medium text-slate-700">
                {weather.timestamp || weather.last_updated || "Unavailable"}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                {weather.stale ? "Stale cached data" : weather.cached ? "Cached data" : "Live data"} · {weather.source}
              </p>
            </div>
          </div>
        ) : weatherLoading ? null : (
          <p className="text-sm text-slate-500">Weather data not available.</p>
        )}

        <div className="flex justify-end">
          <button
            type="button"
            disabled={weatherLoading}
            onClick={() => handleWeatherFetch(
              weather?.latitude ?? 17.38405,
              weather?.longitude ?? 78.45636,
              true
            )}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {weatherLoading ? "Refreshing..." : "Refresh Weather"}
          </button>
        </div>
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
