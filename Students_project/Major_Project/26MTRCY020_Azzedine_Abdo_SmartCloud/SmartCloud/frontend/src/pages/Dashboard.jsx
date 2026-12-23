
import { useCallback, useEffect, useState } from "react";

import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  Clock3,
  Cloud,
  Cpu,
  Database,
  Globe,
  RefreshCw,
  Server,
  ShieldCheck,
  TriangleAlert,
  Zap,
} from "lucide-react";

import {
  dashboardAPI,
  analyticsAPI,
} from "../services/api";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

// =========================================
// Helpers
// =========================================

function numberValue(...values) {
  for (const value of values) {
    if (
      value !== undefined &&
      value !== null &&
      value !== ""
    ) {
      const parsed = Number(value);

      if (Number.isFinite(parsed)) {
        return parsed;
      }
    }
  }

  return 0;
}

function formatNumber(value) {
  return new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 2,
  }).format(numberValue(value));
}

function formatPercent(value) {
  return `${numberValue(value).toFixed(1)}%`;
}

function getStatus(server = {}) {
  if (
    server.healthy === true ||
    String(server.status).toLowerCase() === "healthy"
  ) {
    return "Healthy";
  }

  if (
    server.healthy === false ||
    String(server.status).toLowerCase() === "unhealthy"
  ) {
    return "Unhealthy";
  }

  return server.status || "Unknown";
}

// =========================================
// Normalize Dashboard API Response
// =========================================

function normalizeDashboard(data = {}) {
  const metrics = data.metrics || {};
  const instanceData = data.instances || {};

  // Actual server list is inside instances.servers
  const servers = Array.isArray(instanceData.servers)
    ? instanceData.servers
    : Array.isArray(data.servers)
      ? data.servers
      : Array.isArray(instanceData)
        ? instanceData
        : Array.isArray(metrics.servers)
          ? metrics.servers
          : [];

  // Instance statistics
  const totalInstances = numberValue(
    instanceData.total,
    data.total_instances,
    metrics.total_instances,
    servers.length
  );

  const activeInstances = numberValue(
    instanceData.active,
    data.active_instances,
    metrics.active_instances,
    servers.filter(
      (server) => server.healthy === true && !server.draining
    ).length
  );

  const healthy = numberValue(
    instanceData.healthy,
    data.healthy_instances,
    data.healthy_servers,
    metrics.healthy_instances,
    metrics.healthy_servers,
    servers.filter(
      (server) => getStatus(server) === "Healthy"
    ).length
  );

  const unhealthy = numberValue(
    instanceData.unhealthy,
    data.unhealthy_instances,
    data.unhealthy_servers,
    metrics.unhealthy_instances,
    metrics.unhealthy_servers,
    servers.filter(
      (server) => getStatus(server) === "Unhealthy"
    ).length
  );

  // Request statistics
  const totalRequests = numberValue(
    metrics.total_requests,
    metrics.totalRequests
  );

  const successfulRequests = numberValue(
    metrics.successful_requests,
    metrics.successfulRequests
  );

  const failedRequests = numberValue(
    metrics.failed_requests,
    metrics.failedRequests
  );

  const requestRate = numberValue(
    metrics.request_rate,
    metrics.requests_per_second,
    metrics.rps
  );

  const averageLatency = numberValue(
    metrics.average_latency_ms,
    metrics.avg_latency_ms,
    metrics.averageLatency
  );

  const errorRate = numberValue(
    metrics.error_rate,
    metrics.errorRate,
    totalRequests > 0
      ? (failedRequests / totalRequests) * 100
      : 0
  );

  // Return normalized data for the UI
  return {
    totalRequests,
    successfulRequests,
    failedRequests,
    requestRate,
    averageLatency,
    errorRate,

    totalInstances,
    activeInstances,
    healthy,
    unhealthy,

    servers,

    loadBalancerStatus:
      data.load_balancer?.status || "Unknown",

    policy:
      data.load_balancer?.policy || "Unknown",

    autoscalingEnabled:
      data.autoscaling?.enabled === true,

    cloudBurstingEnabled:
      data.autoscaling?.config?.cloud_bursting_enabled === true,

    cpuUsage: numberValue(
      data.autoscaling?.cpu_usage
    ),
  };
}

// =========================================
// Normalize Analytics Snapshots
// =========================================

function normalizeSnapshots(data = {}) {
  const snapshots =
    data?.snapshots ||
    data?.history ||
    data?.data ||
    [];

  if (!Array.isArray(snapshots)) {
    return [];
  }

  return snapshots.slice(-20).map((item, index) => ({
    time: item.timestamp
      ? new Date(item.timestamp).toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        })
      : `Point ${index + 1}`,

    requests: numberValue(
      item.requests,
      item.total_requests,
      item.request_rate
    ),

    latency: numberValue(
      item.latency,
      item.avg_latency_ms,
      item.average_latency_ms
    ),
  }));
}

// =========================================
// Reusable Components
// =========================================

function MetricCard({
  title,
  value,
  subtitle,
  icon: Icon,
  iconColor,
}) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 transition hover:border-slate-700">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm font-medium text-slate-400">
            {title}
          </p>

          <h3 className="mt-3 text-3xl font-bold tracking-tight text-white">
            {value}
          </h3>
        </div>

        <div className={`rounded-xl bg-slate-800 p-3 ${iconColor}`}>
          <Icon size={21} />
        </div>
      </div>

      <div className="mt-4">
        <p className="text-xs text-slate-500">
          {subtitle}
        </p>
      </div>
    </div>
  );
}

function StatusBadge({ status }) {
  const healthy = status === "Healthy";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${
        healthy
          ? "bg-emerald-500/10 text-emerald-400"
          : "bg-rose-500/10 text-rose-400"
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          healthy ? "bg-emerald-400" : "bg-rose-400"
        }`}
      />

      {status}
    </span>
  );
}

function EmptyState({ message }) {
  return (
    <div className="flex min-h-48 flex-col items-center justify-center text-center">
      <Database size={28} className="mb-3 text-slate-600" />

      <p className="text-sm text-slate-400">
        {message}
      </p>
    </div>
  );
}

// =========================================
// Dashboard Page
// =========================================

export default function Dashboard() {
  const [dashboard, setDashboard] = useState(null);
  const [chartData, setChartData] = useState([]);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  // =======================================
  // Load Dashboard Data
  // =======================================

  const loadDashboard = useCallback(async (manual = false) => {
    if (manual) {
      setRefreshing(true);
    }

    try {
      const results = await Promise.allSettled([
        dashboardAPI.get(),
        analyticsAPI.get(),
      ]);

      // Dashboard API
      const dashboardResult = results[0];

      if (dashboardResult.status === "rejected") {
        throw dashboardResult.reason;
      }

      const dashboardData = dashboardResult.value?.data;

      if (!dashboardData) {
        throw new Error("Dashboard API returned empty data.");
      }

      setDashboard(
        normalizeDashboard(dashboardData)
      );

      // Analytics API
      const analyticsResult = results[1];

      if (analyticsResult.status === "fulfilled") {
        const analyticsData = analyticsResult.value?.data;

        setChartData(
          normalizeSnapshots(analyticsData || {})
        );
      } else {
        setChartData([]);
      }

      setError("");
      setLastUpdated(new Date());

    } catch (err) {
      console.error("Dashboard loading error:", err);

      setError(
        err.response?.data?.message ||
        err.message ||
        "Unable to connect to SmartCloud Backend."
      );

    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  // =======================================
  // Automatic Refresh
  // =======================================

  useEffect(() => {
    loadDashboard();

    const interval = setInterval(() => {
      loadDashboard();
    }, 5000);

    return () => clearInterval(interval);
  }, [loadDashboard]);

  // =======================================
  // Default Statistics
  // =======================================

  const stats = dashboard || {
    totalRequests: 0,
    successfulRequests: 0,
    failedRequests: 0,
    requestRate: 0,
    averageLatency: 0,
    errorRate: 0,

    totalInstances: 0,
    activeInstances: 0,
    healthy: 0,
    unhealthy: 0,

    servers: [],

    loadBalancerStatus: "Unknown",
    policy: "Unknown",
    autoscalingEnabled: false,
    cloudBurstingEnabled: false,
    cpuUsage: 0,
  };

  // =======================================
  // Dashboard UI
  // =======================================

  return (
    <div className="min-h-screen space-y-7 bg-slate-950 p-5 text-white md:p-8">

      {/* Header */}

      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm text-slate-400">
            <Cloud size={16} className="text-cyan-400" />

            SmartCloud Platform

            <span className="text-slate-600">/</span>

            Overview
          </div>

          <h1 className="text-3xl font-bold tracking-tight">
            Dashboard
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            Monitor your cloud infrastructure and system performance.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="rounded-xl border border-slate-800 bg-slate-900 px-4 py-2 text-xs text-slate-400">
            {lastUpdated
              ? `Updated ${lastUpdated.toLocaleTimeString()}`
              : "Waiting for data"}
          </div>

          <button
            onClick={() => loadDashboard(true)}
            disabled={refreshing}
            className="flex items-center gap-2 rounded-xl bg-cyan-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw
              size={16}
              className={refreshing ? "animate-spin" : ""}
            />

            Refresh
          </button>
        </div>
      </div>

      {/* Backend Connection Error */}

      {error && (
        <div className="flex items-start gap-3 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4">
          <TriangleAlert
            size={20}
            className="mt-0.5 shrink-0 text-rose-400"
          />

          <div>
            <p className="font-semibold text-rose-300">
              Backend connection problem
            </p>

            <p className="mt-1 text-sm text-rose-200/80">
              {error}
            </p>

            <p className="mt-2 text-xs text-slate-400">
              Make sure the SmartCloud backend is running on port 8080.
            </p>
          </div>
        </div>
      )}

      {/* Loading */}

      {loading && !dashboard && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-10 text-center">
          <RefreshCw
            size={28}
            className="mx-auto animate-spin text-cyan-400"
          />

          <p className="mt-4 text-sm text-slate-400">
            Loading infrastructure metrics...
          </p>
        </div>
      )}

      {/* Dashboard Content */}

      {!loading && (
        <>
          {/* Metric Cards */}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">

            <MetricCard
              title="Total Requests"
              value={formatNumber(stats.totalRequests)}
              subtitle="Requests received"
              icon={Activity}
              iconColor="text-cyan-400"
            />

            <MetricCard
              title="Request Rate"
              value={`${formatNumber(stats.requestRate)} RPS`}
              subtitle="Requests per second"
              icon={Zap}
              iconColor="text-amber-400"
            />

            <MetricCard
              title="Average Latency"
              value={`${formatNumber(stats.averageLatency)} ms`}
              subtitle="Average response time"
              icon={Clock3}
              iconColor="text-violet-400"
            />

            <MetricCard
              title="Error Rate"
              value={formatPercent(stats.errorRate)}
              subtitle="Failed request percentage"
              icon={ShieldCheck}
              iconColor="text-emerald-400"
            />

          </div>

          {/* Infrastructure Overview */}

          <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">

            {/* Performance Chart */}

            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 xl:col-span-2">
              <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold">
                    Performance Overview
                  </h2>

                  <p className="mt-1 text-xs text-slate-500">
                    Recorded analytics snapshots
                  </p>
                </div>

                <div className="flex gap-4 text-xs text-slate-400">
                  <span className="flex items-center gap-2">
                    <span className="h-2 w-2 rounded-full bg-cyan-400" />
                    Requests
                  </span>

                  <span className="flex items-center gap-2">
                    <span className="h-2 w-2 rounded-full bg-violet-400" />
                    Latency
                  </span>
                </div>
              </div>

              {chartData.length > 0 ? (
                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={chartData}>
                      <defs>
                        <linearGradient
                          id="requestsGradient"
                          x1="0"
                          y1="0"
                          x2="0"
                          y2="1"
                        >
                          <stop
                            offset="5%"
                            stopColor="#22d3ee"
                            stopOpacity={0.25}
                          />

                          <stop
                            offset="95%"
                            stopColor="#22d3ee"
                            stopOpacity={0}
                          />
                        </linearGradient>

                        <linearGradient
                          id="latencyGradient"
                          x1="0"
                          y1="0"
                          x2="0"
                          y2="1"
                        >
                          <stop
                            offset="5%"
                            stopColor="#a78bfa"
                            stopOpacity={0.2}
                          />

                          <stop
                            offset="95%"
                            stopColor="#a78bfa"
                            stopOpacity={0}
                          />
                        </linearGradient>
                      </defs>

                      <CartesianGrid
                        stroke="#1e293b"
                        strokeDasharray="4 4"
                      />

                      <XAxis
                        dataKey="time"
                        stroke="#64748b"
                        tick={{ fontSize: 11 }}
                      />

                      <YAxis
                        stroke="#64748b"
                        tick={{ fontSize: 11 }}
                      />

                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0f172a",
                          border: "1px solid #334155",
                          borderRadius: "12px",
                          color: "#fff",
                        }}
                      />

                      <Area
                        type="monotone"
                        dataKey="requests"
                        stroke="#22d3ee"
                        fill="url(#requestsGradient)"
                        strokeWidth={2}
                      />

                      <Area
                        type="monotone"
                        dataKey="latency"
                        stroke="#a78bfa"
                        fill="url(#latencyGradient)"
                        strokeWidth={2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState message="No analytics history is available yet. Recorded snapshots will appear here." />
              )}
            </div>

            {/* Instance Summary */}

            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
              <div className="mb-6">
                <h2 className="text-lg font-semibold">
                  Infrastructure
                </h2>

                <p className="mt-1 text-xs text-slate-500">
                  Current server instance status
                </p>
              </div>

              <div className="mb-6 flex items-center justify-center">
                <div className="flex h-36 w-36 flex-col items-center justify-center rounded-full border-8 border-slate-800">
                  <Server
                    size={23}
                    className="text-cyan-400"
                  />

                  <span className="mt-2 text-3xl font-bold">
                    {formatNumber(stats.totalInstances)}
                  </span>

                  <span className="text-xs text-slate-500">
                    Total instances
                  </span>
                </div>
              </div>

              <div className="space-y-4">

                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-2 text-sm text-slate-400">
                    <CheckCircle2
                      size={16}
                      className="text-emerald-400"
                    />

                    Healthy
                  </span>

                  <span className="font-semibold text-emerald-400">
                    {stats.healthy}
                  </span>
                </div>

                <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full rounded-full bg-emerald-400 transition-all"
                    style={{
                      width: `${
                        stats.totalInstances > 0
                          ? Math.min(
                              100,
                              (stats.healthy / stats.totalInstances) * 100
                            )
                          : 0
                      }%`,
                    }}
                  />
                </div>

                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-2 text-sm text-slate-400">
                    <TriangleAlert
                      size={16}
                      className="text-rose-400"
                    />

                    Unhealthy
                  </span>

                  <span className="font-semibold text-rose-400">
                    {stats.unhealthy}
                  </span>
                </div>

                <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full rounded-full bg-rose-400 transition-all"
                    style={{
                      width: `${
                        stats.totalInstances > 0
                          ? Math.min(
                              100,
                              (stats.unhealthy / stats.totalInstances) * 100
                            )
                          : 0
                      }%`,
                    }}
                  />
                </div>

              </div>
            </div>
          </div>

          {/* Server Instances Table */}

          <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 p-5">
              <div>
                <h2 className="text-lg font-semibold">
                  Server Instances
                </h2>

                <p className="mt-1 text-xs text-slate-500">
                  Registered backend servers
                </p>
              </div>

              <div className="flex items-center gap-2 rounded-lg bg-slate-800 px-3 py-2 text-xs text-slate-400">
                <Globe size={15} />

                {stats.totalInstances} instances
              </div>
            </div>

            {stats.servers.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[650px] text-left">
                  <thead className="bg-slate-950/60 text-xs uppercase tracking-wider text-slate-500">
                    <tr>
                      <th className="px-5 py-4 font-medium">
                        Instance
                      </th>

                      <th className="px-5 py-4 font-medium">
                        Address
                      </th>

                      <th className="px-5 py-4 font-medium">
                        Pool
                      </th>

                      <th className="px-5 py-4 font-medium">
                        Connections
                      </th>

                      <th className="px-5 py-4 font-medium">
                        Status
                      </th>
                    </tr>
                  </thead>

                  <tbody className="divide-y divide-slate-800">
                    {stats.servers.map((server, index) => (
                      <tr
                        key={server.id || index}
                        className="transition hover:bg-slate-800/40"
                      >
                        <td className="px-5 py-4">
                          <div className="flex items-center gap-3">
                            <div className="rounded-lg bg-slate-800 p-2">
                              <Server
                                size={17}
                                className="text-cyan-400"
                              />
                            </div>

                            <span className="text-sm font-medium text-white">
                              {server.id || `Instance ${index + 1}`}
                            </span>
                          </div>
                        </td>

                        <td className="px-5 py-4 text-sm text-slate-400">
                          {server.url || "—"}
                        </td>

                        <td className="px-5 py-4">
                          <span className="rounded-lg bg-slate-800 px-2.5 py-1 text-xs text-slate-300">
                            {server.pool || "private"}
                          </span>
                        </td>

                        <td className="px-5 py-4 text-sm text-slate-300">
                          {numberValue(server.connections)}
                        </td>

                        <td className="px-5 py-4">
                          <StatusBadge
                            status={getStatus(server)}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState message="No server instances were returned by the backend." />
            )}
          </div>

          {/* System Status */}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">

            <div className="flex items-center gap-4 rounded-2xl border border-slate-800 bg-slate-900 p-5">
              <div className="rounded-xl bg-cyan-500/10 p-3 text-cyan-400">
                <Cpu size={22} />
              </div>

              <div>
                <p className="text-sm text-slate-400">
                  Load Balancer
                </p>

                <p className="mt-1 font-semibold text-white">
                  {stats.loadBalancerStatus}
                </p>

                <p className="mt-1 text-xs text-slate-500">
                  Policy: {stats.policy}
                </p>
              </div>

              <ArrowUpRight
                size={18}
                className="ml-auto text-slate-500"
              />
            </div>

            <div className="flex items-center gap-4 rounded-2xl border border-slate-800 bg-slate-900 p-5">
              <div className="rounded-xl bg-emerald-500/10 p-3 text-emerald-400">
                <ShieldCheck size={22} />
              </div>

              <div>
                <p className="text-sm text-slate-400">
                  Health Monitoring
                </p>

                <p className="mt-1 font-semibold text-white">
                  {stats.unhealthy > 0
                    ? "Attention required"
                    : "Monitoring"}
                </p>

                <p className="mt-1 text-xs text-slate-500">
                  {stats.healthy} healthy / {stats.unhealthy} unhealthy
                </p>
              </div>

              <ArrowDownRight
                size={18}
                className="ml-auto text-slate-500"
              />
            </div>

            <div className="flex items-center gap-4 rounded-2xl border border-slate-800 bg-slate-900 p-5">
              <div className="rounded-xl bg-violet-500/10 p-3 text-violet-400">
                <Cloud size={22} />
              </div>

              <div>
                <p className="text-sm text-slate-400">
                  Cloud Infrastructure
                </p>

                <p className="mt-1 font-semibold text-white">
                  SmartCloud
                </p>

                <p className="mt-1 text-xs text-slate-500">
                  Auto-scaling: {stats.autoscalingEnabled ? "Enabled" : "Disabled"}
                </p>
              </div>

              <Globe
                size={18}
                className="ml-auto text-slate-500"
              />
            </div>

          </div>
        </>
      )}
    </div>
  );
}
