
import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import {
  Search,
  Bell,
  RefreshCw,
  Wifi,
  WifiOff,
  ChevronDown,
} from "lucide-react";
import { checkBackendConnection } from "../services/api";

const pageNames = {
  "/": "Dashboard",
  "/load-balancer": "Load Balancer",
  "/instances": "Server Instances",
  "/autoscaling": "Auto Scaling",
  "/bursting": "Cloud Bursting",
  "/health": "Health Monitoring",
  "/rolling-updates": "Rolling Updates",
  "/load-testing": "Load Testing",
  "/analytics": "Analytics",
  "/cost": "Cost Management",
  "/settings": "Settings",
};

export default function Topbar() {
  const location = useLocation();

  const [connected, setConnected] = useState(false);
  const [checking, setChecking] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);

  const pageTitle = pageNames[location.pathname] || "SmartCloud";

  const checkConnection = async () => {
    try {
      setChecking(true);
      const response = await checkBackendConnection();
      setConnected(Boolean(response));
      setLastUpdated(new Date());
    } catch {
      setConnected(false);
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    checkConnection();

    const interval = setInterval(checkConnection, 15000);
    return () => clearInterval(interval);
  }, []);

  return (
    <header className="sticky top-0 z-30 flex h-[76px] items-center justify-between border-b border-slate-800 bg-[#0b1120]/95 px-6 backdrop-blur-xl lg:px-8">
      {/* Page title */}
      <div>
        <p className="text-xs text-slate-500">SmartCloud Platform</p>
        <h2 className="mt-1 text-lg font-semibold text-white">
          {pageTitle}
        </h2>
      </div>

      {/* Right controls */}
      <div className="flex items-center gap-3">
        {/* Backend status */}
        <div className="hidden items-center gap-2 rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 sm:flex">
          {connected ? (
            <Wifi size={16} className="text-emerald-400" />
          ) : (
            <WifiOff size={16} className="text-red-400" />
          )}

          <span
            className={`text-xs font-medium ${
              connected ? "text-emerald-400" : "text-red-400"
            }`}
          >
            {connected ? "Backend Online" : "Backend Offline"}
          </span>
        </div>

        {/* Refresh */}
        <button
          onClick={checkConnection}
          disabled={checking}
          title="Check backend connection"
          className="rounded-xl border border-slate-800 bg-slate-900 p-2.5 text-slate-400 transition hover:text-cyan-400 disabled:opacity-50"
        >
          <RefreshCw
            size={18}
            className={checking ? "animate-spin" : ""}
          />
        </button>

        {/* Last update */}
        <div className="hidden text-right xl:block">
          <p className="text-[10px] text-slate-500">Last connection check</p>
          <p className="mt-1 text-xs text-slate-300">
            {lastUpdated
              ? lastUpdated.toLocaleTimeString()
              : "Not checked"}
          </p>
        </div>

        {/* Notifications - visual placeholder */}
        <button
          type="button"
          title="Notifications"
          className="relative rounded-xl border border-slate-800 bg-slate-900 p-2.5 text-slate-400 hover:text-white"
        >
          <Bell size={18} />
          <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-cyan-400" />
        </button>

        {/* User */}
        <div className="hidden items-center gap-2 border-l border-slate-800 pl-4 md:flex">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-cyan-500/10 text-sm font-bold text-cyan-400">
            A
          </div>

          <div>
            <p className="text-xs font-semibold text-white">
              Administrator
            </p>
            <p className="text-[10px] text-slate-500">
              System Admin
            </p>
          </div>

          <ChevronDown size={15} className="text-slate-500" />
        </div>
      </div>
    </header>
  );
}
