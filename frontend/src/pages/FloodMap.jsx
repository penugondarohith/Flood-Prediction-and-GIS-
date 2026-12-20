import { useEffect, useMemo, useState } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from "react-leaflet";
import { AlertCircle, RefreshCw } from "lucide-react";
import {
  generateFloodPredictions,
  getFloodLocations,
  getFloodObservations,
  getFloodPredictions,
} from "../services/api";

const RISK_COLORS = {
  low: "#16a34a",
  moderate: "#eab308",
  medium: "#eab308",
  high: "#f97316",
  very_high: "#dc2626",
  "very high": "#dc2626",
};

function getMarkerColor(props, dataType) {
  if (dataType !== "model_predictions") return "#2563eb";
  const risk = String(props?.risk_category || "").toLowerCase();
  if (RISK_COLORS[risk]) return RISK_COLORS[risk];
  if (props?.predicted_class === 1) return "#dc2626";
  if (props?.predicted_class === 0) return "#16a34a";
  return "#2563eb";
}

function MapFocus({ coordinates, zoom = 9 }) {
  const map = useMap();
  useEffect(() => {
    if (coordinates) {
      map.flyTo([coordinates[1], coordinates[0]], zoom, { duration: 0.8 });
    }
  }, [coordinates, map, zoom]);
  return null;
}

export default function FloodMap() {
  const [geo, setGeo] = useState(null);
  const [riskFilter, setRiskFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedCoordinates, setSelectedCoordinates] = useState(null);
  const [showObservations, setShowObservations] = useState(true);
  const [showPredictions, setShowPredictions] = useState(true);
  const [refreshingPredictions, setRefreshingPredictions] = useState(false);
  const [refreshMessage, setRefreshMessage] = useState("");

  useEffect(() => {
    let active = true;
    Promise.allSettled([getFloodObservations(), getFloodPredictions()])
      .then((results) => {
        if (!active) return;
        const observations = results[0].status === "fulfilled"
          ? results[0].value.data
          : { available: false, features: [], message: "Failed to load observation GeoJSON." };
        let predictions = results[1].status === "fulfilled"
          ? results[1].value.data
          : { available: false, features: [], message: "Failed to load prediction GeoJSON." };
        if (!predictions.available && results[1].status === "rejected") {
          return getFloodLocations().then((legacyResult) => {
            if (!active) return;
            const legacyData = legacyResult.data;
            if (legacyData.data_type === "model_predictions") {
              predictions = legacyData;
            } else if (results[0].status === "rejected") {
              setGeo({ observations: legacyData, predictions });
              return;
            }
            if (!observations.available && legacyData.data_type === "observed_locations") {
              setGeo({ observations: legacyData, predictions });
              return;
            }
            setGeo({ observations, predictions });
          }).catch((fallbackError) => {
            if (active) {
              setError(
                fallbackError.response?.data?.error ||
                  fallbackError.message ||
                  "The flood map API is unavailable or does not expose a compatible locations endpoint."
              );
              setGeo({ observations, predictions });
            }
          });
        }
        if (!observations.available && !predictions.available) {
          setError(
            results.find((result) => result.status === "rejected")?.reason?.response?.data?.error ||
              "Failed to load flood map data."
          );
        }
        setGeo({ observations, predictions });
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const refreshPredictions = async () => {
    setRefreshingPredictions(true);
    setRefreshMessage("");
    setError("");
    try {
      const generated = await generateFloodPredictions();
      const refreshed = await getFloodPredictions();
      setGeo((current) => ({
        observations: current?.observations || {
          available: false,
          features: [],
          message: "Observation data is unavailable.",
        },
        predictions: refreshed.data,
      }));
      setRefreshMessage(
        generated.data.message ||
          `Loaded ${refreshed.data.count || 0} current model predictions.`
      );
    } catch (err) {
      setError(
        err.response?.data?.reason ||
          err.response?.data?.error ||
          err.message ||
          "Unable to generate or refresh model predictions."
      );
    } finally {
      setRefreshingPredictions(false);
    }
  };

  const allFeatures = useMemo(() => [
    ...(geo?.observations?.features || []).map((feature) => ({
      ...feature,
      properties: { ...(feature.properties || {}), __layer: "observations" },
    })),
    ...(geo?.predictions?.features || []).map((feature) => ({
      ...feature,
      properties: { ...(feature.properties || {}), __layer: "model_predictions" },
    })),
  ], [geo]);

  const visibleFeatures = useMemo(
    () => allFeatures.filter((feature) =>
      feature.properties.__layer === "observations"
        ? showObservations
        : showPredictions
    ),
    [allFeatures, showObservations, showPredictions]
  );

  const filteredFeatures = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();
    return visibleFeatures.filter((feature) => {
      const props = feature.properties || {};
      const dataType = props.__layer;
      const risk = String(props.risk_category || props.observed_flood_area_category || "")
        .toLowerCase()
        .trim()
        .replace(/_/g, " ");
      const filterRisk = riskFilter.replace(/_/g, " ");
      const matchesRisk =
        dataType !== "model_predictions" || riskFilter === "all" || risk === filterRisk;
      const searchable = [
        props.location_name,
        props.location_identifier,
        props.district,
        props.state,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      const matchesSearch =
        !normalizedSearch || searchable.includes(normalizedSearch);
      return matchesRisk && matchesSearch;
    });
  }, [visibleFeatures, riskFilter, search]);

  const searchCoordinates = useMemo(() => {
    if (!search) return null;
    const feature = visibleFeatures.find((feat) => {
      const props = feat.properties || {};
      const searchable = [
        props.location_name,
        props.location_identifier,
        props.district,
        props.state,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return searchable.includes(search.trim().toLowerCase());
    });
    return feature ? feature.geometry.coordinates : null;
  }, [visibleFeatures, search]);

  const searchMatches = useMemo(() => {
    const term = search.trim().toLowerCase();
    if (!term) return [];
    return visibleFeatures.filter((feature) => {
      const props = feature.properties || {};
      const searchable = [
        props.location_name,
        props.district_name,
        props.location_identifier,
        props.district,
        props.state,
      ].filter(Boolean).join(" ").toLowerCase();
      return searchable.includes(term);
    }).slice(0, 8);
  }, [visibleFeatures, search]);

  const predictionsAvailable = geo?.predictions?.available === true;
  const observationsAvailable = geo?.observations?.available === true;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">
            Flood Observations &amp; Model Predictions Map
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Observations and validated model outputs are fetched and displayed as separate layers.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-xs font-medium text-slate-600">
            <input
              type="checkbox"
              checked={showObservations}
              onChange={(event) => setShowObservations(event.target.checked)}
            />
            Observations ({geo?.observations?.count ?? 0})
          </label>
          <label className="flex items-center gap-2 text-xs font-medium text-slate-600">
            <input
              type="checkbox"
              checked={showPredictions}
              onChange={(event) => setShowPredictions(event.target.checked)}
            />
            Model predictions ({geo?.predictions?.count ?? 0})
          </label>
        </div>

        <button
          type="button"
          onClick={refreshPredictions}
          disabled={refreshingPredictions}
          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${refreshingPredictions ? "animate-spin" : ""}`} />
          {refreshingPredictions
            ? "Refreshing..."
            : predictionsAvailable
              ? "Refresh Predictions"
              : "Generate Predictions"}
        </button>

        {predictionsAvailable && <div className="flex items-center gap-2">
          <label
            className="text-xs font-medium text-slate-600"
            htmlFor="riskFilter"
          >
            Filter Risk:
          </label>
          <select
            id="riskFilter"
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700"
          >
            <option value="all">All Categories</option>
            <option value="low">Low Risk</option>
            <option value="moderate">Moderate Risk</option>
            <option value="high">High Risk</option>
            <option value="very_high">Very High Risk</option>
          </select>
        </div>}

        <div className="relative flex items-center gap-2">
          <label
            className="text-xs font-medium text-slate-600"
            htmlFor="locationSearch"
          >
            Search Location:
          </label>
          <input
            id="locationSearch"
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="District or location"
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700"
            onKeyDown={(event) => {
              if (event.key === "Enter" && searchMatches.length > 0) {
                event.preventDefault();
                const first = searchMatches[0];
                setSearch(first.properties?.location_name || search);
                setSelectedCoordinates(first.geometry?.coordinates || null);
              }
            }}
          />
          {search && searchMatches.length > 0 && (
            <div className="absolute top-full left-0 z-10 mt-1 max-h-60 w-full overflow-auto rounded-lg border border-slate-200 bg-white shadow-lg">
              {searchMatches.map((match, idx) => {
                const props = match.properties || {};
                const locationName = props.location_name || `Location #${idx + 1}`;
                const districtName = props.district || "";
                const stateName = props.state || props.admin_region || "";
                const isPrediction = props.__layer === "model_predictions";
                const riskCategory = isPrediction ? props.risk_category : "";
                const floodProbability = isPrediction ? props.flood_probability : undefined;

                return (
                  <div
                    key={idx}
                    onClick={() => {
                      setSearch(locationName);
                      setSelectedCoordinates(match.geometry.coordinates);
                    }}
                    className="cursor-pointer select-none border-b border-slate-200 px-4 py-2 text-sm text-slate-700 hover:bg-slate-100"
                  >
                    <div className="font-medium text-slate-900">{locationName}</div>
                    <div className="flex flex-wrap gap-2 text-xs">
                      {districtName && (
                        <span className="rounded-full bg-slate-100 px-3 py-1.5 font-medium text-slate-700">
                          {districtName}
                        </span>
                      )}
                      {stateName && (
                        <span className="rounded-full bg-slate-100 px-3 py-1.5 font-medium text-slate-700">
                          {stateName}
                        </span>
                      )}
                      {riskCategory && (
                        <span className="rounded-full bg-slate-100 px-3 py-1.5 font-medium text-slate-700">
                          {riskCategory}
                        </span>
                      )}
                      {floodProbability !== undefined && (
                        <span className="rounded-full bg-slate-100 px-3 py-1.5 font-medium text-slate-700">
                          {(floodProbability * 100).toFixed(1)}% Probability
                        </span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
          {search && searchMatches.length === 0 && (
            <div className="absolute top-full left-0 z-10 mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-500 shadow-lg">
              No matching district location found.
            </div>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}
      {refreshMessage && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800" role="status">
          {refreshMessage}
        </div>
      )}
      {predictionsAvailable && geo.predictions.prediction_generated_at_utc && (
        <p className="text-xs text-slate-500">
          Latest model output: {new Date(geo.predictions.prediction_generated_at_utc).toLocaleString()}
        </p>
      )}

      {!loading && !observationsAvailable && !predictionsAvailable && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">No Current GeoJSON Data Available</p>
            <p className="mt-0.5 text-xs">
              Observation and prediction datasets are both unavailable.
            </p>
          </div>
        </div>
      )}
      {!loading && observationsAvailable && (
        <div className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm text-blue-800" role="status">
          {geo.observations.message} Observed flood-area categories are not shown as model risk.
        </div>
      )}
      {!loading && !predictionsAvailable && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800" role="status">
          No current model predictions: {geo?.predictions?.message || "A validated trained model and prediction data are required."}
        </div>
      )}

      <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="h-[500px] w-full">
          <MapContainer
            center={[26.2, 92.9]}
            zoom={6}
            className="h-full w-full"
          >
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            {filteredFeatures.map((feat, idx) => {
              const coords = feat.geometry?.coordinates;
              if (!Array.isArray(coords) || coords.length < 2) return null;
              const [lon, lat] = coords;
              const props = feat.properties || {};
              const isPrediction = props.__layer === "model_predictions";
              const color = getMarkerColor(props, props.__layer);
              return (
                <CircleMarker
                  key={idx}
                  center={[lat, lon]}
                  radius={7}
                  pathOptions={{ color, fillColor: color, fillOpacity: 0.75 }}
                >
                  <Popup>
                    <div className="space-y-1 text-xs">
                      <p className="font-semibold text-slate-900">
                        {props.location_name || props.district_name || props.district || `Location #${idx + 1}`}
                      </p>
                      <p>
                        Data: {isPrediction ? "Model prediction" : "Observed record"}
                      </p>
                      <p>
                        Coords: {lat.toFixed(4)}, {lon.toFixed(4)}
                      </p>
                      {isPrediction && props.predicted_label && (
                        <p>Classification: {props.predicted_label}</p>
                      )}
                      {isPrediction && props.flood_probability !== undefined && (
                        <p>
                          Probability: {(props.flood_probability * 100).toFixed(1)}%
                        </p>
                      )}
                      {isPrediction && props.risk_category && (
                        <p>Risk Category: {props.risk_category}</p>
                      )}
                      {isPrediction && [
                        ["Rainfall", props.rainfall, "mm/day"],
                        ["Elevation", props.elevation, "m"],
                        ["Slope", props.slope, "°"],
                        ["River distance", props.river_distance, "m"],
                        ["Land-cover code", props.land_cover, ""],
                      ].map(([label, value, unit]) =>
                        typeof value === "number" && Number.isFinite(value) ? (
                          <p key={label}>
                            {label}: {value.toFixed(2)} {unit}
                          </p>
                        ) : null
                      )}
                      {isPrediction && props.model_version && (
                        <p>Model version: {props.model_version}</p>
                      )}
                      {isPrediction && props.input_data_timestamp && (
                        <p>Source data date: {props.input_data_timestamp}</p>
                      )}
                      {isPrediction && props.prediction_generated_at_utc && (
                        <p>
                          Prediction generated: {new Date(props.prediction_generated_at_utc).toLocaleString()}
                        </p>
                      )}
                      {!isPrediction && typeof props.observed_flood_area_percent === "number" && (
                        <p>Observed Flooded Area: {props.observed_flood_area_percent.toFixed(2)}%</p>
                      )}
                      {props.Population !== undefined && (
                        <p>Population: {props.Population.toLocaleString()}</p>
                      )}
                      {!isPrediction && props.data_type === "observed_district_flood_area" && (
                        <p><strong>Data:</strong> Observed district flooded area</p>
                      )}
                    </div>
                  </Popup>
                </CircleMarker>
              );
            })}
            <MapFocus coordinates={selectedCoordinates} />
          </MapContainer>
        </div>

        {/* Map Legend */}
        <div className="flex flex-wrap items-center gap-6 border-t border-slate-200 bg-slate-50 px-4 py-2.5 text-xs text-slate-700">
          <span className="font-semibold">Legend:</span>
          {observationsAvailable && (
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-blue-600" /> Observed location
            </span>
          )}
          {predictionsAvailable && Object.entries(RISK_COLORS).filter(([risk]) =>
            ["low", "moderate", "high", "very_high"].includes(risk)
          ).map(([risk, color]) => (
            <span key={risk} className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full" style={{ backgroundColor: color }} />
              {risk.replace("_", " ")} risk
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
