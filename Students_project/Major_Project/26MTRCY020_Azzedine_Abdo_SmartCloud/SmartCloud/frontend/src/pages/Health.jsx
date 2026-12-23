
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  HeartPulse,
  Server,
  ShieldCheck,
  ShieldAlert,
  RefreshCw,
  Clock,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Wifi,
} from "lucide-react";
import { healthAPI } from "../services/api";

function MetricCard({ title, value, subtitle, icon: Icon, color }) {
  const styles = {
    blue: "bg-blue-500/10 text-blue-400",
    green: "bg-emerald-500/10 text-emerald-400",
    red: "bg-red-500/10 text-red-400",
    orange: "bg-orange-500/10 text-orange-400",
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-400">{title}</p>
        <div className={`rounded-xl p-3 ${styles[color]}`}>
          <Icon size={20} />
        </div>
      </div>
      <h3 className="mt-5 text-3xl font-bold text-white">{value}</h3>
      <p className="mt-2 text-xs text-slate-500">{subtitle}</p>
    </div>
  );
}

function StatusBadge({ healthy }) {
  return healthy ? (
    <span className="inline-flex items-center gap-2 rounded-full bg-emerald-500/10 px-3 py-1.5 text-xs text-emerald-400">
      <CheckCircle2 size={14} />
      Healthy
    </span>
  ) : (
    <span className="inline-flex items-center gap-2 rounded-full bg-red-500/10 px-3 py-1.5 text-xs text-red-400">
      <XCircle size={14} />
      Unhealthy
    </span>
  );
}

export default function Health() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  const loadHealth = useCallback(async () => {
    try {
      const response = await healthAPI.get();
      const result = response?.data ?? response;

      setData(result);
      setError("");
      setLastUpdated(new Date());
    } catch (err) {
      setError(
        err.response?.data?.message ||
          "Unable to retrieve health monitoring information."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadHealth();

    const interval = setInterval(loadHealth, 5000);
    return () => clearInterval(interval);
  }, [loadHealth]);

  const instances = data?.instances || data?.servers || [];
  const healthy = Number(
    data?.healthy_instances ??
    data?.healthy ??
    instances.filter((item) => item.healthy || item.status === "healthy").length
  );

  const unhealthy = Number(
    data?.unhealthy_instances ??
    data?.unhealthy ??
    instances.filter((item) => !item.healthy && item.status !== "healthy").length
  );

  const total = Number(data?.total_instances ?? data?.total ?? instances.length);
  const checks = Number(data?.total_checks ?? 0);
  const failedChecks = Number(data?.failed_checks ?? 0);
  const healthRate = total > 0 ? (healthy / total) * 100 : 0;

  return (
    <div className="min-h-screen space-y-7 bg-slate-950 p-4 text-white md:p-8">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm text-blue-400">
            <HeartPulse size={17} />
            Infrastructure / Health Monitoring
          </div>
          <h1 className="text-3xl font-bold">Health Monitoring</h1>
          <p className="mt-2 text-sm text-slate-400">
            Monitor server availability and infrastructure health.
          </p>
        </div>

        <button
          onClick={loadHealth}
          disabled={loading}
          className="flex items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-3 text-sm transition hover:bg-slate-800 disabled:opacity-50"
        >
          <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
          Refresh
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-500/20 bg-amber-500/10 p-4">
          <AlertTriangle className="mt-0.5 text-amber-400" size={20} />
          <div>
            <p className="font-medium text-amber-300">
              Monitoring information unavailable
            </p>
            <p className="mt-1 text-sm text-slate-400">{error}</p>
          </div>
        </div>
      )}

      {/* Overall status */}
      <div className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-800 bg-slate-900/70 p-5 sm:flex-row sm:items-center">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-emerald-500/10 p-3 text-emerald-400">
            <ShieldCheck size={24} />
          </div>
          <div>
            <h2 className="font-semibold">Infrastructure Health</h2>
            <p className="mt-1 text-xs text-slate-500">
              Overall registered instance status
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {error ? (
            <span className="text-sm text-amber-400">Unavailable</span>
          ) : loading && !data ? (
            <span className="text-sm text-slate-400">Loading...</span>
          ) : unhealthy > 0 ? (
            <span className="flex items-center gap-2 text-sm text-red-400">
              <ShieldAlert size={17} />
              Attention Required
            </span>
          ) : (
            <span className="flex items-center gap-2 text-sm text-emerald-400">
              <ShieldCheck size={17} />
              Operational
            </span>
          )}
        </div>
      </div>

      {/* Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title="Total Instances"
          value={total}
          subtitle="Registered backend instances"
          icon={Server}
          color="blue"
        />
        <MetricCard
          title="Healthy Instances"
          value={healthy}
          subtitle="Instances responding to health checks"
          icon={CheckCircle2}
          color="green"
        />
        <MetricCard
          title="Unhealthy Instances"
          value={unhealthy}
          subtitle="Instances currently marked unhealthy"
          icon={ShieldAlert}
          color="red"
        />
        <MetricCard
          title="Health Rate"
          value={`${healthRate.toFixed(1)}%`}
          subtitle="Healthy instances percentage"
          icon={Activity}
          color="orange"
        />
      </div>

      {/* Health progress */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-semibold">System Health Overview</h2>
            <p className="mt-1 text-xs text-slate-500">
              Healthy instances compared to total instances
            </p>
          </div>
          <span className="text-xl font-bold text-emerald-400">
            {healthRate.toFixed(1)}%
          </span>
        </div>

        <div className="mt-6 h-3 overflow-hidden rounded-full bg-slate-800">
          <div
            className="h-full rounded-full bg-emerald-500 transition-all duration-500"
            style={{ width: `${healthRate}%` }}
          />
        </div>

        <div className="mt-3 flex justify-between text-xs text-slate-500">
          <span>{healthy} healthy</span>
          <span>{unhealthy} unhealthy</span>
        </div>
      </div>

      {/* Check statistics */}
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-blue-500/10 p-3 text-blue-400">
              <Wifi size={21} />
            </div>
            <div>
              <p className="text-sm text-slate-400">Total Health Checks</p>
              <h3 className="mt-1 text-2xl font-bold">{checks}</h3>
            </div>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-red-500/10 p-3 text-red-400">
              <AlertTriangle size={21} />
            </div>
            <div>
              <p className="text-sm text-slate-400">Failed Health Probes</p>
              <h3 className="mt-1 text-2xl font-bold">{failedChecks}</h3>
            </div>
          </div>
        </div>
      </div>

      {/* Instance table */}
      <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/70">
        <div className="flex items-center justify-between border-b border-slate-800 p-5">
          <div>
            <h2 className="font-semibold">Instance Health Status</h2>
            <p className="mt-1 text-xs text-slate-500">
              Health check results for registered instances.
            </p>
          </div>
          <span className="rounded-lg bg-blue-500/10 px-3 py-1.5 text-xs text-blue-400">
            {instances.length} instances
          </span>
        </div>

        {instances.length === 0 ? (
          <div className="py-12 text-center">
            <HeartPulse className="mx-auto mb-3 text-slate-600" size={34} />
            <p className="text-sm text-slate-400">
              No instance health details available.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs uppercase text-slate-500">
                  <th className="px-5 py-4 font-medium">Instance</th>
                  <th className="px-5 py-4 font-medium">Address</th>
                  <th className="px-5 py-4 font-medium">Status</th>
                  <th className="px-5 py-4 font-medium">Last Check</th>
                  <th className="px-5 py-4 font-medium">Health Message</th>
                </tr>
              </thead>
              <tbody>
                {instances.map((instance, index) => {
                  const isHealthy =
                    instance.healthy === true ||
                    instance.status === "healthy";

                  return (
                    <tr
                      key={instance.id || index}
                      className="border-b border-slate-800/70 last:border-0"
                    >
                      <td className="px-5 py-4 font-medium text-white">
                        {instance.id || instance.server_id || `server-${index + 1}`}
                      </td>
                      <td className="px-5 py-4 text-slate-400">
                        {instance.url || instance.address || "—"}
                      </td>
                      <td className="px-5 py-4">
                        <StatusBadge healthy={isHealthy} />
                      </td>
                      <td className="px-5 py-4 text-slate-400">
                        {instance.last_health_check
                          ? new Date(instance.last_health_check).toLocaleString()
                          : "—"}
                      </td>
                      <td className="px-5 py-4 text-slate-400">
                        {instance.health_message || instance.message || "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="flex flex-col justify-between gap-2 text-xs text-slate-500 sm:flex-row">
        <span className="flex items-center gap-2">
          <Clock size={14} />
          Last updated: {lastUpdated ? lastUpdated.toLocaleTimeString() : "Not available"}
        </span>
        <span>Automatic refresh every 5 seconds</span>
      </div>
    </div>
  );
}
