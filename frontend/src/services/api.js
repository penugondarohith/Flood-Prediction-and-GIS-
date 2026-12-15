import axios from "axios";

const api = axios.create({
  baseURL:
    import.meta.env.VITE_API_BASE_URL ||
    import.meta.env.VITE_API_URL ||
    "http://127.0.0.1:5000",
  timeout: 10000,
});

export const getHealth = () => api.get("/api/health");
export const getDatasets = () => api.get("/api/datasets");
export const getDataSummary = () => api.get("/api/data/summary");
export const getDataStatus = () => api.get("/api/data/status");
export const getEda = () => api.get("/api/data/eda");
export const getModelStatus = () => api.get("/api/models/status");
export const getModelMetrics = () => api.get("/api/models/metrics");
export const getFeatureImportance = () => api.get("/api/models/feature-importance");

// Phase 4 endpoints
export const getDashboard = () => api.get("/api/dashboard");
export const getFloodLocations = () => api.get("/api/flood-locations");
export const predictFlood = (payload) => api.post("/api/predict", payload);
export const getPredictionHistory = () => api.get("/api/prediction-history");
export const getModelInfo = () => api.get("/api/model-info");
export const getAnalytics = () => api.get("/api/analytics");

// Phase 6 endpoints
export const getWeather = (lat, lon) =>
  api.get("/api/weather", { params: { lat, lon } });
export const searchLocations = (q) =>
  api.get("/api/location-search", { params: { q } });
export const getAlerts = () => api.get("/api/alerts");
export const acknowledgeAlert = (alertId) =>
  api.post("/api/alerts/acknowledge", { alert_id: alertId });
export const getNotifications = () => api.get("/api/notifications");
export const getAlertPreferences = () => api.get("/api/alert-preferences");
export const saveAlertPreferences = (prefs) =>
  api.post("/api/alert-preferences", prefs);
export const explainPrediction = (payload) =>
  api.post("/api/explain-prediction", payload);
export const getHistoricalFloods = () => api.get("/api/historical-floods");

export default api;
