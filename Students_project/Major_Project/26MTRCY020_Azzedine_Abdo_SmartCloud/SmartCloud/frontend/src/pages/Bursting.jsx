
import { useCallback, useEffect, useState } from "react";
import {
  Cloud,
  CloudCog,
  RefreshCw,
  Server,
  Globe,
  DollarSign,
  Activity,
  ShieldCheck,
  AlertCircle,
  Clock,
  ArrowUpRight,
  ArrowDownRight,
} from "lucide-react";
import { burstingAPI } from "../services/api";

function StatCard({ title, value, subtitle, icon: Icon, color = "blue" }) {
  const colors = {
    blue: "bg-blue-500/10 text-blue-400",
    purple: "bg-purple-500/10 text-purple-400",
    green: "bg-emerald-500/10 text-emerald-400",
    orange: "bg-orange-500/10 text-orange-400",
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

function PoolCard({ title, description, count, maximum, icon: Icon, color }) {
  const percentage =
    maximum > 0 ? Math.min((count / maximum) * 100, 100) : 0;

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
      <div className="flex items-center gap-3">
        <div className={`rounded-xl p-3 ${color}`}>
          <Icon size={23} />
        </div>

        <div>
          <h3 className="font-semibold text-white">{title}</h3>
          <p className="text-xs text-slate-500">{description}</p>
        </div>
      </div>

      <div className="mt-7 flex items-end justify-between">
        <div>
          <span className="text-4xl font-bold text-white">{count}</span>
          <span className="ml-2 text-sm text-slate-500">
            / {maximum || "—"} instances
          </span>
        </div>

        <span className="text-sm font-medium text-slate-400">
          {percentage.toFixed(0)}%
        </span>
      </div>

      <div className="mt-4 h-2 overflow-hidden rounded-full bg-slate-800">
        <div
          className="h-full rounded-full bg-blue-500 transition-all duration-500"
          style={{ width: `${percentage}%` }}
        />
      </div>

      <div className="mt-4 flex items-center justify-between text-xs text-slate-500">
        <span>Capacity utilization</span>
        <span>{count} active</span>
      </div>
    </div>
  );
}

function InstanceTable({ instances = [] }) {
  if (!instances.length) {
    return (
      <div className="py-12 text-center">
        <Server className="mx-auto mb-3 text-slate-600" size={32} />
        <p className="text-sm text-slate-400">
          No public cloud instances are currently running.
        </p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-slate-800 text-xs uppercase text-slate-500">
            <th className="px-4 py-4 font-medium">Instance</th>
            <th className="px-4 py-4 font-medium">Pool</th>
            <th className="px-4 py-4 font-medium">Hourly cost</th>
            <th className="px-4 py-4 font-medium">Status</th>
          </tr>
        </thead>

        <tbody>
          {instances.map((instance, index) => (
            <tr
              key={instance.id || instance.server_id || index}
              className="border-b border-slate-800/70 last:border-0"
            >
              <td className="px-4 py-4 font-medium text-white">
                {instance.id || instance.server_id || `public-server-${index + 1}`}
              </td>

              <td className="px-4 py-4 text-slate-400">
                {instance.pool || "Public"}
              </td>

              <td className="px-4 py-4 text-slate-300">
                ${(Number(instance.hourly_cost ?? instance.cost_per_hour ?? 0)).toFixed(3)}
              </td>

              <td className="px-4 py-4">
                <span className="inline-flex items-center gap-2 rounded-full bg-emerald-500/10 px-3 py-1 text-xs text-emerald-400">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  {instance.status || "Running"}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Bursting() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  const loadData = useCallback(async () => {
    try {
      const response = await burstingAPI.get();
      const result = response?.data ?? response;

      setData(result);
      setError("");
      setLastUpdated(new Date());
    } catch (err) {
      setError(
        err.response?.data?.message ||
          "Cloud Bursting service is currently unavailable."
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

  const pools = data?.pools || {};

  const privatePool = pools.private || {};
  const publicPool = pools.public || {};

  const privateCount = Number(
    privatePool.active ?? privatePool.count ?? data?.private_instances ?? 0
  );

  const publicCount = Number(
    publicPool.active ?? publicPool.count ?? data?.public_instances?.length ?? 0
  );

  const privateMaximum = Number(
    privatePool.maximum ?? privatePool.max_instances ?? 5
  );

  const publicMaximum = Number(
    publicPool.maximum ?? publicPool.max_instances ?? 3
  );

  const publicInstances = Array.isArray(data?.public_instances)
    ? data.public_instances
    : [];

  const totalCost = Number(
    data?.total_cost ?? data?.estimated_total_cost ?? 0
  );

  const hourlyRate = Number(
    data?.estimated_hourly_cost ?? data?.hourly_cost ?? 0
  );

  const enabled = data?.enabled ?? data?.config?.enabled ?? true;

  return (
    <div className="min-h-screen space-y-7 bg-slate-950 p-4 text-white md:p-8">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm text-blue-400">
            <Cloud size={17} />
            Infrastructure / Cloud Bursting
          </div>

          <h1 className="text-3xl font-bold">Cloud Bursting</h1>

          <p className="mt-2 text-sm text-slate-400">
            Extend private infrastructure into public cloud capacity.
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
          <AlertCircle className="mt-0.5 text-amber-400" size={20} />

          <div>
            <p className="font-medium text-amber-300">
              Cloud Bursting data unavailable
            </p>
            <p className="mt-1 text-sm text-slate-400">{error}</p>
          </div>
        </div>
      )}

      {/* Service status */}
      <div className="flex flex-col justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-5 sm:flex-row sm:items-center">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-blue-500/10 p-3 text-blue-400">
            <CloudCog size={23} />
          </div>

          <div>
            <h3 className="font-semibold">Cloud Bursting Service</h3>
            <p className="text-xs text-slate-500">
              Automatic public capacity management
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`h-2 w-2 rounded-full ${
              error
                ? "bg-amber-400"
                : enabled
                  ? "bg-emerald-400"
                  : "bg-slate-500"
            }`}
          />

          <span className="text-sm text-slate-300">
            {error ? "Unavailable" : enabled ? "Enabled" : "Disabled"}
          </span>
        </div>
      </div>

      {/* Statistics */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Private Instances"
          value={loading && !data ? "—" : privateCount}
          subtitle="Instances in private infrastructure"
          icon={Server}
          color="blue"
        />

        <StatCard
          title="Public Instances"
          value={loading && !data ? "—" : publicCount}
          subtitle="Burst capacity instances"
          icon={Globe}
          color="purple"
        />

        <StatCard
          title="Estimated Hourly Cost"
          value={`$${hourlyRate.toFixed(3)}`}
          subtitle="Current estimated public cost per hour"
          icon={DollarSign}
          color="orange"
        />

        <StatCard
          title="Total Recorded Cost"
          value={`$${totalCost.toFixed(3)}`}
          subtitle="Accumulated recorded cost"
          icon={Activity}
          color="green"
        />
      </div>

      {/* Pools */}
      <div>
        <div className="mb-4">
          <h2 className="text-xl font-semibold">Infrastructure Pools</h2>
          <p className="mt-1 text-sm text-slate-500">
            Private and public capacity utilization.
          </p>
        </div>

        <div className="grid gap-5 lg:grid-cols-2">
          <PoolCard
            title="Private Cloud Pool"
            description="Primary infrastructure"
            count={privateCount}
            maximum={privateMaximum}
            icon={ShieldCheck}
            color="bg-blue-500/10 text-blue-400"
          />

          <PoolCard
            title="Public Cloud Pool"
            description="Additional burst infrastructure"
            count={publicCount}
            maximum={publicMaximum}
            icon={Globe}
            color="bg-purple-500/10 text-purple-400"
          />
        </div>
      </div>

      {/* Bursting information */}
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-2">
          <h2 className="font-semibold">Bursting Overview</h2>

          <div className="mt-6 space-y-5">
            <div className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="rounded-lg bg-blue-500/10 p-2 text-blue-400">
                  <Server size={19} />
                </div>
                <span className="text-sm text-slate-300">
                  Private capacity
                </span>
              </div>

              <span className="font-semibold">
                {privateCount} / {privateMaximum}
              </span>
            </div>

            <div className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="rounded-lg bg-purple-500/10 p-2 text-purple-400">
                  <Globe size={19} />
                </div>
                <span className="text-sm text-slate-300">
                  Public capacity
                </span>
              </div>

              <span className="font-semibold">
                {publicCount} / {publicMaximum}
              </span>
            </div>

            <div className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="rounded-lg bg-emerald-500/10 p-2 text-emerald-400">
                  <DollarSign size={19} />
                </div>
                <span className="text-sm text-slate-300">
                  Public instance rate
                </span>
              </div>

              <span className="font-semibold">
                ${(Number(data?.public_instance_cost ?? data?.cost_per_instance ?? 0.05)).toFixed(3)} / hour
              </span>
            </div>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-2">
            <Clock className="text-blue-400" size={19} />
            <h2 className="font-semibold">Last Updated</h2>
          </div>

          <p className="mt-5 text-2xl font-bold">
            {lastUpdated
              ? lastUpdated.toLocaleTimeString()
              : "Not available"}
          </p>

          <p className="mt-2 text-xs text-slate-500">
            Automatic refresh every 5 seconds.
          </p>

          <div className="mt-6 flex items-center gap-2 text-xs text-emerald-400">
            <Activity size={15} />
            Live monitoring
          </div>
        </div>
      </div>

      {/* Public instances */}
      <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/70">
        <div className="flex items-center justify-between border-b border-slate-800 p-5">
          <div>
            <h2 className="font-semibold">Public Cloud Instances</h2>
            <p className="mt-1 text-xs text-slate-500">
              Instances currently registered in the public pool.
            </p>
          </div>

          <span className="rounded-lg bg-purple-500/10 px-3 py-1.5 text-xs text-purple-400">
            {publicInstances.length} instances
          </span>
        </div>

        <InstanceTable instances={publicInstances} />
      </div>

      {/* Information */}
      <div className="rounded-2xl border border-blue-500/20 bg-blue-500/5 p-5">
        <div className="flex items-start gap-3">
          <Cloud className="mt-1 text-blue-400" size={21} />

          <div>
            <h3 className="font-semibold text-blue-300">
              How Cloud Bursting Works
            </h3>

            <p className="mt-2 text-sm leading-6 text-slate-400">
              SmartCloud uses private infrastructure as its primary resource.
              When private capacity reaches its configured limit, additional
              workloads can be assigned to public cloud instances. Public
              instances are tracked separately to monitor their running cost.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
