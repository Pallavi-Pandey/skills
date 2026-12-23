
import { useCallback, useEffect, useState } from "react";
import {
  RefreshCw,
  Rocket,
  Server,
  CheckCircle2,
  AlertTriangle,
  Clock,
  Activity,
  Layers,
  ShieldCheck,
  RotateCcw,
} from "lucide-react";
import { rollingAPI } from "../services/api";

function Metric({ title, value, subtitle, icon: Icon, color }) {
  const colors = {
    blue: "bg-blue-500/10 text-blue-400",
    green: "bg-emerald-500/10 text-emerald-400",
    orange: "bg-orange-500/10 text-orange-400",
    purple: "bg-purple-500/10 text-purple-400",
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-400">{title}</p>
        <div className={`rounded-xl p-3 ${colors[color]}`}>
          <Icon size={20} />
        </div>
      </div>
      <h3 className="mt-5 text-3xl font-bold text-white">{value}</h3>
      <p className="mt-2 text-xs text-slate-500">{subtitle}</p>
    </div>
  );
}

function Status({ value }) {
  const normalized = String(value || "unknown").toLowerCase();

  const styles = {
    completed: "bg-emerald-500/10 text-emerald-400",
    success: "bg-emerald-500/10 text-emerald-400",
    running: "bg-blue-500/10 text-blue-400",
    in_progress: "bg-blue-500/10 text-blue-400",
    failed: "bg-red-500/10 text-red-400",
    rolling_back: "bg-orange-500/10 text-orange-400",
    unknown: "bg-slate-700/50 text-slate-400",
  };

  const labels = {
    in_progress: "In Progress",
    rolling_back: "Rolling Back",
  };

  return (
    <span className={`rounded-full px-3 py-1.5 text-xs ${styles[normalized] || styles.unknown}`}>
      {labels[normalized] || normalized.replaceAll("_", " ")}
    </span>
  );
}

export default function RollingUpdates() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  const loadData = useCallback(async () => {
    try {
      const response = await rollingAPI.get();
      const result = response?.data ?? response;

      setData(result);
      setError("");
      setLastUpdated(new Date());
    } catch (err) {
      setError(
        err.response?.data?.message ||
          "Rolling Updates service is currently unavailable."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 5000);
    return () => clearInterval(interval);
  }, [loadData]);

  const status = data?.status || "idle";
  const progress = Number(data?.progress ?? 0);
  const instances = data?.instances || data?.updated_instances || [];
  const total = Number(data?.total_instances ?? instances.length);
  const updated = Number(data?.updated_count ?? data?.updated ?? 0);
  const failed = Number(data?.failed_count ?? data?.failed ?? 0);
  const active = ["running", "in_progress", "rolling_back"].includes(
    String(status).toLowerCase()
  );

  return (
    <div className="min-h-screen space-y-7 bg-slate-950 p-4 text-white md:p-8">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm text-blue-400">
            <Rocket size={17} />
            Infrastructure / Rolling Updates
          </div>
          <h1 className="text-3xl font-bold">Rolling Updates</h1>
          <p className="mt-2 text-sm text-slate-400">
            Update server instances progressively while maintaining service availability.
          </p>
        </div>

        <button
          onClick={loadData}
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
              Rolling Updates data unavailable
            </p>
            <p className="mt-1 text-sm text-slate-400">{error}</p>
          </div>
        </div>
      )}

      {/* Main status */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
        <div className="flex flex-col justify-between gap-5 sm:flex-row sm:items-center">
          <div className="flex items-center gap-4">
            <div className="rounded-xl bg-blue-500/10 p-4 text-blue-400">
              <Rocket size={26} />
            </div>
            <div>
              <h2 className="text-lg font-semibold">Deployment Status</h2>
              <p className="mt-1 text-sm text-slate-500">
                Current rolling deployment operation
              </p>
            </div>
          </div>

          <Status value={error ? "unknown" : status} />
        </div>

        <div className="mt-8">
          <div className="mb-3 flex justify-between text-sm">
            <span className="text-slate-400">Update Progress</span>
            <span className="font-semibold text-white">
              {Math.min(100, Math.max(0, progress)).toFixed(0)}%
            </span>
          </div>

          <div className="h-3 overflow-hidden rounded-full bg-slate-800">
            <div
              className="h-full rounded-full bg-blue-500 transition-all duration-500"
              style={{
                width: `${Math.min(100, Math.max(0, progress))}%`,
              }}
            />
          </div>

          <div className="mt-3 flex justify-between text-xs text-slate-500">
            <span>{updated} updated</span>
            <span>{total} total instances</span>
          </div>
        </div>

        {active && (
          <div className="mt-5 flex items-center gap-2 text-xs text-blue-400">
            <Activity size={15} />
            Deployment operation is active.
          </div>
        )}
      </div>

      {/* Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Metric
          title="Total Instances"
          value={total}
          subtitle="Instances in deployment"
          icon={Server}
          color="blue"
        />
        <Metric
          title="Updated"
          value={updated}
          subtitle="Successfully updated instances"
          icon={CheckCircle2}
          color="green"
        />
        <Metric
          title="Failed"
          value={failed}
          subtitle="Instances with update failures"
          icon={AlertTriangle}
          color="orange"
        />
        <Metric
          title="Batch Size"
          value={data?.batch_size ?? "—"}
          subtitle="Instances per update batch"
          icon={Layers}
          color="purple"
        />
      </div>

      {/* Deployment configuration */}
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-purple-500/10 p-3 text-purple-400">
              <Layers size={21} />
            </div>
            <h2 className="font-semibold">Update Configuration</h2>
          </div>

          <div className="mt-6 space-y-4">
            <div className="flex justify-between border-b border-slate-800 pb-3">
              <span className="text-sm text-slate-400">Batch Size</span>
              <span className="text-sm font-medium">
                {data?.batch_size ?? "1"}
              </span>
            </div>

            <div className="flex justify-between border-b border-slate-800 pb-3">
              <span className="text-sm text-slate-400">Drain Timeout</span>
              <span className="text-sm font-medium">
                {data?.drain_timeout ?? "60"} seconds
              </span>
            </div>

            <div className="flex justify-between border-b border-slate-800 pb-3">
              <span className="text-sm text-slate-400">Health Wait Timeout</span>
              <span className="text-sm font-medium">
                {data?.health_wait_timeout ?? "30"} seconds
              </span>
            </div>

            <div className="flex justify-between">
              <span className="text-sm text-slate-400">Rollback on Failure</span>
              <span className="text-sm font-medium text-emerald-400">
                {data?.rollback_on_failure === false ? "Disabled" : "Enabled"}
              </span>
            </div>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-emerald-500/10 p-3 text-emerald-400">
              <ShieldCheck size={21} />
            </div>
            <h2 className="font-semibold">Zero-Downtime Strategy</h2>
          </div>

          <div className="mt-6 space-y-5">
            {[
              ["Create replacement", "Start a new instance before removing the old one."],
              ["Health verification", "Wait until the replacement passes health checks."],
              ["Connection draining", "Allow existing requests to finish."],
              ["Remove old instance", "Remove the old instance after successful verification."],
            ].map(([title, description], index) => (
              <div key={title} className="flex gap-3">
                <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-blue-500/10 text-xs text-blue-400">
                  {index + 1}
                </div>
                <div>
                  <p className="text-sm font-medium text-white">{title}</p>
                  <p className="mt-1 text-xs leading-5 text-slate-500">
                    {description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Instance list */}
      <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/70">
        <div className="flex items-center justify-between border-b border-slate-800 p-5">
          <div>
            <h2 className="font-semibold">Deployment Instances</h2>
            <p className="mt-1 text-xs text-slate-500">
              Instance-level deployment information.
            </p>
          </div>
          <span className="rounded-lg bg-blue-500/10 px-3 py-1.5 text-xs text-blue-400">
            {instances.length} records
          </span>
        </div>

        {instances.length === 0 ? (
          <div className="py-12 text-center">
            <Server className="mx-auto mb-3 text-slate-600" size={34} />
            <p className="text-sm text-slate-400">
              No deployment instance records are available.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs uppercase text-slate-500">
                  <th className="px-5 py-4 font-medium">Instance</th>
                  <th className="px-5 py-4 font-medium">Version</th>
                  <th className="px-5 py-4 font-medium">Status</th>
                  <th className="px-5 py-4 font-medium">Updated At</th>
                </tr>
              </thead>
              <tbody>
                {instances.map((instance, index) => (
                  <tr
                    key={instance.id || index}
                    className="border-b border-slate-800/70 last:border-0"
                  >
                    <td className="px-5 py-4 font-medium text-white">
                      {instance.id || instance.server_id || `server-${index + 1}`}
                    </td>
                    <td className="px-5 py-4 text-slate-400">
                      {instance.version || instance.app_version || "—"}
                    </td>
                    <td className="px-5 py-4">
                      <Status value={instance.status || "unknown"} />
                    </td>
                    <td className="px-5 py-4 text-slate-400">
                      {instance.updated_at
                        ? new Date(instance.updated_at).toLocaleString()
                        : "—"}
                    </td>
                  </tr>
                ))}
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
        <span className="flex items-center gap-2">
          <RotateCcw size={14} />
          Automatic refresh every 5 seconds
        </span>
      </div>
    </div>
  );
}
