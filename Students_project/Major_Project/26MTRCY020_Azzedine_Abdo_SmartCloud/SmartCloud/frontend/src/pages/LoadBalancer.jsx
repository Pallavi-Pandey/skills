
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Check,
  Network,
  RefreshCw,
  Scale,
  Server,
  Settings2,
  ShieldCheck,
  Zap,
  AlertTriangle,
} from "lucide-react";

import {
  loadBalancerAPI,
  instancesAPI,
} from "../services/api";

const POLICIES = [
  {
    id: "round_robin",
    name: "Round Robin",
    description:
      "Distributes incoming requests sequentially across available healthy servers.",
    icon: Network,
    color: "text-cyan-400",
    background: "bg-cyan-500/10",
    details: "Equal distribution",
  },
  {
    id: "least_connections",
    name: "Least Connections",
    description:
      "Sends each new request to the healthy server with the fewest active connections.",
    icon: Scale,
    color: "text-violet-400",
    background: "bg-violet-500/10",
    details: "Connection-aware routing",
  },
  {
    id: "weighted",
    name: "Weighted Round Robin",
    description:
      "Distributes requests according to each server's configured weight.",
    icon: Zap,
    color: "text-amber-400",
    background: "bg-amber-500/10",
    details: "Weight-based distribution",
  },
];

function getPolicyName(policy) {
  const normalized = String(policy || "")
    .toLowerCase()
    .replaceAll("-", "_")
    .replaceAll(" ", "_");

  if (normalized.includes("least")) {
    return "least_connections";
  }

  if (normalized.includes("weighted")) {
    return "weighted";
  }

  if (normalized.includes("round")) {
    return "round_robin";
  }

  return normalized;
}

function getServerStatus(server) {
  return server.healthy === false ||
    server.status === "unhealthy"
    ? "Unhealthy"
    : server.healthy === true ||
      server.status === "healthy"
      ? "Healthy"
      : server.status || "Unknown";
}

export default function LoadBalancer() {
  const [currentPolicy, setCurrentPolicy] = useState("round_robin");
  const [selectedPolicy, setSelectedPolicy] = useState("round_robin");
  const [servers, setServers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadData = useCallback(async (manual = false) => {
    if (manual) setRefreshing(true);

    try {
      const results = await Promise.allSettled([
        loadBalancerAPI.getPolicy(),
        instancesAPI.getAll(),
      ]);

      if (results[0].status === "rejected") {
        throw results[0].reason;
      }

      const policyData = results[0].value.data;

      const policy = getPolicyName(
        policyData.policy ||
        policyData.current_policy ||
        policyData.algorithm ||
        "round_robin"
      );

      setCurrentPolicy(policy);
      setSelectedPolicy(policy);

      if (results[1].status === "fulfilled") {
        const instanceData = results[1].value.data;
        setServers(
          Array.isArray(instanceData)
            ? instanceData
            : instanceData.instances ||
              instanceData.servers ||
              []
        );
      }

      setError("");
    } catch (err) {
      setError(err.message || "Failed to load load balancer data.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadData();

    const interval = setInterval(() => {
      loadData();
    }, 5000);

    return () => clearInterval(interval);
  }, [loadData]);

  const handleApplyPolicy = async () => {
    if (selectedPolicy === currentPolicy) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const result = await loadBalancerAPI.updatePolicy(
        selectedPolicy
      );

      const responseData = result.data;

      const confirmedPolicy = getPolicyName(
        responseData.policy ||
        responseData.current_policy ||
        responseData.algorithm ||
        selectedPolicy
      );

      setCurrentPolicy(confirmedPolicy);
      setSelectedPolicy(confirmedPolicy);

      setSuccess("Load balancing policy updated successfully.");
    } catch (err) {
      setError(
        err.message || "Unable to update load balancing policy."
      );
    } finally {
      setSaving(false);
    }
  };

  const healthyServers = servers.filter(
    (server) => getServerStatus(server) === "Healthy"
  );

  const unhealthyServers = servers.filter(
    (server) => getServerStatus(server) === "Unhealthy"
  );

  const activePolicy = POLICIES.find(
    (policy) => policy.id === currentPolicy
  );

  return (
    <div className="min-h-screen space-y-7 bg-slate-950 p-5 text-white md:p-8">

      {/* Header */}
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm text-slate-400">
            <Network size={16} className="text-cyan-400" />
            SmartCloud
            <span className="text-slate-600">/</span>
            Load Balancer
          </div>

          <h1 className="text-3xl font-bold">
            Load Balancer
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            Manage request distribution and routing algorithms.
          </p>
        </div>

        <button
          onClick={() => loadData(true)}
          disabled={refreshing}
          className="flex items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm text-slate-300 transition hover:border-cyan-500/50 hover:text-white disabled:opacity-50"
        >
          <RefreshCw
            size={16}
            className={refreshing ? "animate-spin" : ""}
          />
          Refresh
        </button>
      </div>

      {/* Notifications */}
      {error && (
        <div className="flex items-start gap-3 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          <AlertTriangle size={19} />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="flex items-center gap-3 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm text-emerald-300">
          <Check size={19} />
          {success}
        </div>
      )}

      {/* Summary */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">

        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <div className="flex items-center justify-between">
            <span className="text-sm text-slate-400">
              Total Servers
            </span>
            <Server className="text-cyan-400" size={21} />
          </div>

          <p className="mt-3 text-3xl font-bold">
            {servers.length}
          </p>

          <p className="mt-2 text-xs text-slate-500">
            Registered backend instances
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <div className="flex items-center justify-between">
            <span className="text-sm text-slate-400">
              Healthy Servers
            </span>
            <ShieldCheck className="text-emerald-400" size={21} />
          </div>

          <p className="mt-3 text-3xl font-bold text-emerald-400">
            {healthyServers.length}
          </p>

          <p className="mt-2 text-xs text-slate-500">
            Available for routing
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <div className="flex items-center justify-between">
            <span className="text-sm text-slate-400">
              Unhealthy Servers
            </span>
            <Activity className="text-rose-400" size={21} />
          </div>

          <p className="mt-3 text-3xl font-bold text-rose-400">
            {unhealthyServers.length}
          </p>

          <p className="mt-2 text-xs text-slate-500">
            Excluded from healthy routing
          </p>
        </div>

      </div>

      {/* Current Policy */}
      <div className="rounded-2xl border border-cyan-500/20 bg-gradient-to-r from-cyan-500/10 to-slate-900 p-6">
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
          <div>
            <div className="flex items-center gap-2 text-sm text-cyan-400">
              <Settings2 size={17} />
              Active Routing Algorithm
            </div>

            <h2 className="mt-3 text-2xl font-bold">
              {activePolicy?.name || currentPolicy}
            </h2>

            <p className="mt-2 max-w-xl text-sm text-slate-400">
              {activePolicy?.description ||
                "The active routing algorithm returned by the backend."}
            </p>
          </div>

          <div className="flex items-center gap-2 self-start rounded-xl border border-emerald-500/20 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-400 md:self-center">
            <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
            Active
          </div>
        </div>
      </div>

      {/* Policy Selection */}
      <section>
        <div className="mb-5">
          <h2 className="text-xl font-bold">
            Routing Strategy
          </h2>

          <p className="mt-1 text-sm text-slate-400">
            Select how incoming requests should be distributed.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
          {POLICIES.map((policy) => {
            const Icon = policy.icon;
            const selected = selectedPolicy === policy.id;
            const active = currentPolicy === policy.id;

            return (
              <button
                key={policy.id}
                type="button"
                onClick={() => {
                  setSelectedPolicy(policy.id);
                  setSuccess("");
                }}
                className={`relative rounded-2xl border p-5 text-left transition ${
                  selected
                    ? "border-cyan-500 bg-cyan-500/5"
                    : "border-slate-800 bg-slate-900 hover:border-slate-600"
                }`}
              >
                <div className="flex items-start justify-between">
                  <div className={`rounded-xl p-3 ${policy.background} ${policy.color}`}>
                    <Icon size={23} />
                  </div>

                  {active && (
                    <span className="rounded-full bg-emerald-500/10 px-3 py-1 text-xs text-emerald-400">
                      Current
                    </span>
                  )}

                  {!active && selected && (
                    <span className="rounded-full bg-cyan-500/10 px-3 py-1 text-xs text-cyan-400">
                      Selected
                    </span>
                  )}
                </div>

                <h3 className="mt-5 text-lg font-semibold">
                  {policy.name}
                </h3>

                <p className="mt-2 min-h-16 text-sm leading-6 text-slate-400">
                  {policy.description}
                </p>

                <div className="mt-5 border-t border-slate-800 pt-4 text-xs text-slate-500">
                  {policy.details}
                </div>
              </button>
            );
          })}
        </div>

        <div className="mt-5 flex flex-col justify-between gap-4 rounded-2xl border border-slate-800 bg-slate-900 p-5 sm:flex-row sm:items-center">
          <div>
            <p className="font-semibold">
              Apply routing configuration
            </p>

            <p className="mt-1 text-xs text-slate-500">
              The change will be sent to the SmartCloud backend.
            </p>
          </div>

          <button
            onClick={handleApplyPolicy}
            disabled={
              loading ||
              saving ||
              selectedPolicy === currentPolicy
            }
            className="flex items-center justify-center gap-2 rounded-xl bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {saving ? (
              <RefreshCw size={17} className="animate-spin" />
            ) : (
              <Check size={17} />
            )}

            {saving ? "Applying..." : "Apply Policy"}
          </button>
        </div>
      </section>

      {/* Backend Servers */}
      <section className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-800 p-5">
          <div>
            <h2 className="text-lg font-semibold">
              Backend Server Pool
            </h2>

            <p className="mt-1 text-xs text-slate-500">
              Servers registered in the load balancer.
            </p>
          </div>

          <Server size={21} className="text-cyan-400" />
        </div>

        {servers.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[650px] text-left">
              <thead className="bg-slate-950/50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-4 font-medium">Server</th>
                  <th className="px-5 py-4 font-medium">Endpoint</th>
                  <th className="px-5 py-4 font-medium">Weight</th>
                  <th className="px-5 py-4 font-medium">Connections</th>
                  <th className="px-5 py-4 font-medium">Status</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-800">
                {servers.map((server, index) => {
                  const healthy = getServerStatus(server) === "Healthy";

                  return (
                    <tr
                      key={server.id || index}
                      className="transition hover:bg-slate-800/40"
                    >
                      <td className="px-5 py-4 text-sm font-medium">
                        {server.id || `Server ${index + 1}`}
                      </td>

                      <td className="px-5 py-4 text-sm text-slate-400">
                        {server.url || "—"}
                      </td>

                      <td className="px-5 py-4 text-sm text-slate-300">
                        {server.weight ?? 1}
                      </td>

                      <td className="px-5 py-4 text-sm text-slate-300">
                        {server.connections ?? 0}
                      </td>

                      <td className="px-5 py-4">
                        <span
                          className={`rounded-full px-3 py-1 text-xs ${
                            healthy
                              ? "bg-emerald-500/10 text-emerald-400"
                              : "bg-rose-500/10 text-rose-400"
                          }`}
                        >
                          {getServerStatus(server)}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-10 text-center text-sm text-slate-500">
            {loading
              ? "Loading server pool..."
              : "No backend servers are registered."}
          </div>
        )}
      </section>

    </div>
  );
}
