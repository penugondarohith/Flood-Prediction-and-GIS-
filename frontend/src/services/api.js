import axios from "axios";

const isProductionHost = typeof window !== "undefined" && !["localhost", "127.0.0.1"].includes(window.location.hostname);

const api = axios.create({
  baseURL:
    import.meta.env.VITE_API_BASE_URL ||
    import.meta.env.VITE_API_URL ||
    (isProductionHost
      ? "https://flood-prediction-and-gis.onrender.com"
      : "http://127.0.0.1:5000"),
  timeout: 60000,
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
export const getWeather = (lat, lon, forceRefresh = false) =>
  api.get("/api/weather", { params: { lat, lon, refresh: forceRefresh } });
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

// Phase 7 endpoints
export const getSatelliteAvailability = (lat = 26.1445, lon = 91.7362) =>
  api.get("/api/satellite/availability", { params: { lat, lon } });
export const getFloodExtent = () => api.get("/api/flood-extent");
export const getEnvironmentalData = (lat = 26.1445, lon = 91.7362) =>
  api.get("/api/environmental-data", { params: { lat, lon } });
export const getImpactAssessment = (lat = 26.1445, lon = 91.7362) =>
  api.get("/api/impact-assessment", { params: { lat, lon } });
export const generateDecisionSupport = (latitude = 26.1445, longitude = 91.7362) =>
  api.post("/api/decision-support", { latitude, longitude });
export const getPipelineStatus = () => api.get("/api/pipeline/status");
export const runManualPipeline = () => api.post("/api/pipeline/run");

// Phase 8 endpoints
export const getResponseDashboard = (lat = 26.1445, lon = 91.7362) =>
  api.get("/api/response/dashboard", { params: { lat, lon } });
export const getSituationSummary = (lat = 26.1445, lon = 91.7362) =>
  api.get("/api/response/situation-summary", { params: { lat, lon } });
export const getShelters = () => api.get("/api/emergency/shelters");
export const createShelter = (payload) => api.post("/api/emergency/shelters", payload);
export const getResources = () => api.get("/api/emergency/resources");
export const createResource = (payload) => api.post("/api/emergency/resources", payload);
export const planEvacuationRoute = (payload) => api.post("/api/routes/plan", payload);

export default api;
