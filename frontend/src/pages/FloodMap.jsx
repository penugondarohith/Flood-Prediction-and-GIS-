import { useEffect, useMemo, useState } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import { AlertCircle } from "lucide-react";
import { getFloodLocations } from "../services/api";

const RISK_COLORS = {
  low: "#16a34a",
  moderate: "#eab308",
  medium: "#eab308",
  high: "#f97316",
  very_high: "#dc2626",
  "very high": "#dc2626",
};

function getMarkerColor(props) {
  const risk = String(props?.risk_category || "").toLowerCase();
  if (RISK_COLORS[risk]) return RISK_COLORS[risk];
  if (props?.predicted_class === 1) return "#dc2626";
  if (props?.predicted_class === 0) return "#16a34a";
  return "#2563eb";
}

export default function FloodMap() {
  const [geo, setGeo] = useState(null);
  const [riskFilter, setRiskFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    getFloodLocations()
      .then((res) => setGeo(res.data))
      .catch((err) =>
        setError(err.response?.data?.error || "Failed to load GeoJSON data.")
      )
      .finally(() => setLoading(false));
  }, []);

  const filteredFeatures = useMemo(() => {
    const features = geo?.features || [];
    const normalizedSearch = search.trim().toLowerCase();
    return features.filter((feature) => {
      const props = feature.properties || {};
      const risk = String(props.risk_category || "").toLowerCase();
      const matchesRisk = riskFilter === "all" || risk === riskFilter;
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
  }, [geo, riskFilter, search]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Flood Risk Map</h2>
          <p className="mt-1 text-sm text-slate-500">
            Interactive geospatial view of predicted flood-risk locations.
          </p>
        </div>

        <div className="flex items-center gap-2">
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
        </div>

        <div className="flex items-center gap-2">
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
          />
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {!loading && !geo?.available && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">No GeoJSON Prediction Data Available</p>
            <p className="mt-0.5 text-xs">
              {geo?.message ||
                "Run Phase 3 geospatial prediction generation to populate map markers."}
            </p>
          </div>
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
              const color = getMarkerColor(props);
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
                        {props.location_name || `Location #${idx + 1}`}
                      </p>
                      <p>
                        Coords: {lat.toFixed(4)}, {lon.toFixed(4)}
                      </p>
                      <p>
                        Predicted Class:{" "}
                        <strong>
                          {props.predicted_class === 1 ? "Flood" : "No Flood"}
                        </strong>
                      </p>
                      {props.flood_probability !== undefined && (
                        <p>
                          Probability: {(props.flood_probability * 100).toFixed(1)}%
                        </p>
                      )}
                      {props.risk_category && (
                        <p>Risk Category: {props.risk_category}</p>
                      )}
                    </div>
                  </Popup>
                </CircleMarker>
              );
            })}
          </MapContainer>
        </div>

        {/* Map Legend */}
        <div className="flex flex-wrap items-center gap-6 border-t border-slate-200 bg-slate-50 px-4 py-2.5 text-xs text-slate-700">
          <span className="font-semibold">Legend:</span>
          <span className="flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-emerald-600" /> Low Risk /
            No Flood
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-amber-600" /> Moderate Risk
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-orange-500" /> High Risk
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-red-600" /> Very High Risk
          </span>
        </div>
      </div>
    </div>
  );
}
