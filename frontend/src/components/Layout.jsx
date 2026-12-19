import { useEffect, useState } from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bell,
  Clock,
  Droplets,
  FileSpreadsheet,
  Info,
  LayoutDashboard,
  Map,
  Menu,
  Satellite,
  ShieldAlert,
  X,
} from "lucide-react";
import { getHealth } from "../services/api";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/map", label: "Flood Risk Map", icon: Map },
  { to: "/predict", label: "Flood Prediction", icon: Droplets },
  { to: "/monitoring", label: "Monitoring & Alerts", icon: Bell },
  { to: "/satellite", label: "Satellite & Decision", icon: Satellite },
  { to: "/response", label: "Disaster Response", icon: ShieldAlert },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/historical", label: "Historical & Reports", icon: FileSpreadsheet },
  { to: "/history", label: "Prediction History", icon: Clock },
  { to: "/model-info", label: "About / Model Info", icon: Info },
];

export default function Layout({ children }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [backendHealthy, setBackendHealthy] = useState(null);

  useEffect(() => {
    getHealth()
      .then(() => setBackendHealthy(true))
      .catch(() => setBackendHealthy(false));
  }, []);

  return (
    <div className="flex min-h-screen bg-slate-100 text-slate-800">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-20 bg-black/50 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Dark Navy Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-30 flex w-64 flex-col bg-slate-900 text-slate-100 transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <Droplets className="h-6 w-6 text-blue-400" />
            <div>
              <h1 className="text-sm font-bold tracking-wide text-white">
                FloodWatch GIS
              </h1>
              <p className="text-xs text-slate-400">ML Prediction System</p>
            </div>
          </div>
          <button
            className="rounded p-1 text-slate-400 hover:bg-slate-800 lg:hidden"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-blue-600 text-white"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800 px-4 py-3 text-xs text-slate-400">
          <div className="flex items-center gap-2">
            <Activity
              className={`h-3.5 w-3.5 ${
                backendHealthy === true
                  ? "text-emerald-400"
                  : backendHealthy === false
                  ? "text-red-400"
                  : "text-amber-400"
              }`}
            />
            <span>
              API:{" "}
              {backendHealthy === true
                ? "Connected"
                : backendHealthy === false
                ? "Offline"
                : "Checking..."}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:px-8">
          <button
            className="rounded-md p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>
          <div className="text-sm font-medium text-slate-600">
            Environmental Flood Detection &amp; Geospatial Prediction
          </div>
          <div className="hidden text-xs text-slate-400 sm:block">
            Phase 4 Dashboard
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
