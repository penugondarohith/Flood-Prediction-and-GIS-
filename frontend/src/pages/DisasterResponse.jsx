import { useEffect, useState } from "react";
import { Navigation, Package, Plus, ShieldAlert, Warehouse } from "lucide-react";
import {
  createResource,
  createShelter,
  getResources,
  getResponseDashboard,
  getShelters,
  getSituationSummary,
  planEvacuationRoute,
} from "../services/api";

export default function DisasterResponse() {
  const [dash, setDash] = useState(null);
  const [summary, setSummary] = useState(null);
  const [shelters, setShelters] = useState([]);
  const [resources, setResources] = useState([]);
  const [shelterForm, setShelterForm] = useState({
    name: "",
    latitude: "",
    longitude: "",
    capacity: "",
  });
  const [resourceForm, setResourceForm] = useState({
    resource_name: "",
    quantity: "",
    unit: "units",
  });
  const [routeForm, setRouteForm] = useState({
    start_lat: "26.1445",
    start_lon: "91.7362",
    end_lat: "26.1800",
    end_lon: "91.7500",
  });
  const [routeResult, setRouteResult] = useState(null);

  const loadAll = () => {
    getResponseDashboard().then((r) => setDash(r.data)).catch(() => {});
    getSituationSummary().then((r) => setSummary(r.data)).catch(() => {});
    getShelters().then((r) => setShelters(r.data?.shelters || [])).catch(() => {});
    getResources().then((r) => setResources(r.data?.resources || [])).catch(() => {});
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleAddShelter = async (e) => {
    e.preventDefault();
    await createShelter({
      ...shelterForm,
      latitude: Number(shelterForm.latitude),
      longitude: Number(shelterForm.longitude),
      capacity: Number(shelterForm.capacity || 0),
    });
    setShelterForm({ name: "", latitude: "", longitude: "", capacity: "" });
    loadAll();
  };

  const handleAddResource = async (e) => {
    e.preventDefault();
    await createResource({
      ...resourceForm,
      quantity: Number(resourceForm.quantity || 0),
    });
    setResourceForm({ resource_name: "", quantity: "", unit: "units" });
    loadAll();
  };

  const handlePlanRoute = async (e) => {
    e.preventDefault();
    try {
      const r = await planEvacuationRoute({
        start_lat: Number(routeForm.start_lat),
        start_lon: Number(routeForm.start_lon),
        end_lat: Number(routeForm.end_lat),
        end_lon: Number(routeForm.end_lon),
      });
      setRouteResult(r.data);
    } catch (err) {
      setRouteResult(err.response?.data || { available: false, error: "Routing failed." });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">
          Disaster Response &amp; Evacuation Management
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Emergency shelters, relief resources, situation summary, and evacuation route planning.
        </p>
      </div>

      {/* Response Summary Cards */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-xs text-slate-500">Active Alerts</p>
          <p className="mt-1 text-2xl font-bold text-red-600">
            {dash?.active_unacknowledged_alerts ?? 0}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-xs text-slate-500">Registered Shelters</p>
          <p className="mt-1 text-2xl font-bold text-slate-900">
            {dash?.total_shelters ?? 0}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-xs text-slate-500">Tracked Resources</p>
          <p className="mt-1 text-2xl font-bold text-slate-900">
            {dash?.total_resources ?? 0}
          </p>
        </div>
      </div>

      {/* Situation Summary */}
      {summary && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-2">
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <ShieldAlert className="h-5 w-5 text-amber-600" />
            AI-Assisted Situation Summary
          </h3>
          <ul className="list-disc pl-5 text-xs text-slate-600 space-y-1">
            {(summary.checklist || []).map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
          <p className="text-xs text-slate-400">{summary.disclaimer}</p>
        </div>
      )}

      {/* Shelters & Resources */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <Warehouse className="h-5 w-5 text-blue-600" />
            Emergency Shelters
          </h3>
          <form onSubmit={handleAddShelter} className="grid grid-cols-2 gap-2 text-xs">
            <input
              placeholder="Shelter Name"
              value={shelterForm.name}
              onChange={(e) => setShelterForm((p) => ({ ...p, name: e.target.value }))}
              className="col-span-2 rounded border border-slate-300 px-2.5 py-1.5"
              required
            />
            <input
              type="number"
              step="any"
              placeholder="Latitude"
              value={shelterForm.latitude}
              onChange={(e) => setShelterForm((p) => ({ ...p, latitude: e.target.value }))}
              className="rounded border border-slate-300 px-2.5 py-1.5"
              required
            />
            <input
              type="number"
              step="any"
              placeholder="Longitude"
              value={shelterForm.longitude}
              onChange={(e) => setShelterForm((p) => ({ ...p, longitude: e.target.value }))}
              className="rounded border border-slate-300 px-2.5 py-1.5"
              required
            />
            <input
              type="number"
              placeholder="Capacity"
              value={shelterForm.capacity}
              onChange={(e) => setShelterForm((p) => ({ ...p, capacity: e.target.value }))}
              className="rounded border border-slate-300 px-2.5 py-1.5"
            />
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1 rounded bg-blue-600 px-3 py-1.5 font-semibold text-white hover:bg-blue-700"
            >
              <Plus className="h-3.5 w-3.5" /> Add Shelter
            </button>
          </form>
          <div className="space-y-1.5 text-xs">
            {shelters.length === 0 ? (
              <p className="text-slate-500">No shelters registered yet.</p>
            ) : (
              shelters.map((s) => (
                <div key={s.id} className="rounded bg-slate-50 p-2 flex justify-between">
                  <span className="font-medium">{s.name}</span>
                  <span className="text-slate-500">Cap: {s.available_capacity}/{s.capacity}</span>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <Package className="h-5 w-5 text-emerald-600" />
            Relief Resources
          </h3>
          <form onSubmit={handleAddResource} className="grid grid-cols-3 gap-2 text-xs">
            <input
              placeholder="Resource (e.g. Boats)"
              value={resourceForm.resource_name}
              onChange={(e) => setResourceForm((p) => ({ ...p, resource_name: e.target.value }))}
              className="col-span-3 rounded border border-slate-300 px-2.5 py-1.5"
              required
            />
            <input
              type="number"
              placeholder="Qty"
              value={resourceForm.quantity}
              onChange={(e) => setResourceForm((p) => ({ ...p, quantity: e.target.value }))}
              className="rounded border border-slate-300 px-2.5 py-1.5"
              required
            />
            <input
              placeholder="Unit"
              value={resourceForm.unit}
              onChange={(e) => setResourceForm((p) => ({ ...p, unit: e.target.value }))}
              className="rounded border border-slate-300 px-2.5 py-1.5"
            />
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1 rounded bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-700"
            >
              <Plus className="h-3.5 w-3.5" /> Add
            </button>
          </form>
          <div className="space-y-1.5 text-xs">
            {resources.length === 0 ? (
              <p className="text-slate-500">No resources recorded yet.</p>
            ) : (
              resources.map((r) => (
                <div key={r.id} className="rounded bg-slate-50 p-2 flex justify-between">
                  <span className="font-medium">{r.resource_name}</span>
                  <span className="text-slate-500">{r.quantity} {r.unit}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Evacuation Route Planner */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <h3 className="flex items-center gap-2 font-semibold text-slate-900">
          <Navigation className="h-5 w-5 text-blue-600" />
          Evacuation Route Planner (OSRM)
        </h3>
        <form onSubmit={handlePlanRoute} className="grid gap-2 sm:grid-cols-5 text-xs">
          <input
            type="number"
            step="any"
            value={routeForm.start_lat}
            onChange={(e) => setRouteForm((p) => ({ ...p, start_lat: e.target.value }))}
            placeholder="Start Lat"
            className="rounded border border-slate-300 px-2.5 py-1.5"
          />
          <input
            type="number"
            step="any"
            value={routeForm.start_lon}
            onChange={(e) => setRouteForm((p) => ({ ...p, start_lon: e.target.value }))}
            placeholder="Start Lon"
            className="rounded border border-slate-300 px-2.5 py-1.5"
          />
          <input
            type="number"
            step="any"
            value={routeForm.end_lat}
            onChange={(e) => setRouteForm((p) => ({ ...p, end_lat: e.target.value }))}
            placeholder="End Lat"
            className="rounded border border-slate-300 px-2.5 py-1.5"
          />
          <input
            type="number"
            step="any"
            value={routeForm.end_lon}
            onChange={(e) => setRouteForm((p) => ({ ...p, end_lon: e.target.value }))}
            placeholder="End Lon"
            className="rounded border border-slate-300 px-2.5 py-1.5"
          />
          <button
            type="submit"
            className="rounded bg-slate-900 px-3 py-1.5 font-semibold text-white hover:bg-slate-700"
          >
            Plan Route
          </button>
        </form>
        {routeResult && (
          <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-700 space-y-1">
            {routeResult.available ? (
              <>
                <p>
                  Primary Route: <strong>{routeResult.primary_route.distance_km} km</strong>{" "}
                  ({routeResult.primary_route.duration_min} min)
                </p>
                <p className="text-amber-700">{routeResult.safety_warning}</p>
              </>
            ) : (
              <p className="text-red-600">{routeResult.error}</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
