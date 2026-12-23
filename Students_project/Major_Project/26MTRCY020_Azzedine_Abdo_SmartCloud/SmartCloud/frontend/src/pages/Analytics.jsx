
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  RefreshCw,
  TrendingUp,
  Server,
  Clock,
  AlertTriangle,
  BarChart3,
  Cpu,
  Database,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import { analyticsAPI } from "../services/api";

function MetricCard({ title, value, subtitle, icon: Icon, color }) {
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

function ChartCard({ title, subtitle, children }) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="mb-5">
        <h2 className="font-semibold text-white">{title}</h2>
        <p className="mt-1 text-xs text-slate-500">{subtitle}</p>
      </div>
      <div className="h-72 w-full">{children}</div>
    </div>
  );
}

const tooltipStyle = {
  backgroundColor: "#0f172a",
  border: "1px solid #334155",
  borderRadius: "12px",
  color: "#fff",
};

export default function Analytics() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  const loadAnalytics = useCallback(async () => {
    try {
      const response = await analyticsAPI.get(100);
      const result = response?.data ?? response;

      setData(result);
      setError("");
      setLastUpdated(new Date());
    } catch (err) {
      setError(
        err.response?.data?.message ||
          "Unable to retrieve analytics data."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAnalytics();

    const interval = setInterval(loadAnalytics, 10000);
    return () => clearInterval(interval);
  }, [loadAnalytics]);

  const summary = data?.summary || data?.analytics || {};
  const snapshots = data?.snapshots || data?.history || [];

  const chartData = snapshots.map((item, index) => ({
    time: item.timestamp
      ? new Date(item.timestamp).toLocaleTimeString()
      : `Point ${index + 1}`,
    cpu: Number(item.cpu_usage ?? item.cpu ?? 0),
    memory: Number(item.memory_usage ?? item.memory ?? 0),
    latency: Number(item.latency_ms ?? item.avg_latency_ms ?? item.latency ?? 0),
    requests: Number(item.requests ?? item.request_count ?? 0),
    instances: Number(item.instances ?? item.instance_count ?? 0),
    errors: Number(item.errors ?? item.error_count ?? 0),
    cost: Number(item.cost ?? 0),
  }));

  const averageCpu = Number(
    summary.average_cpu ?? summary.avg_cpu ?? summary.cpu_usage ?? 0
  );

  const averageMemory = Number(
    summary.average_memory ?? summary.avg_memory ?? summary.memory_usage ?? 0
  );

  const averageLatency = Number(
    summary.average_latency_ms ??
      summary.avg_latency_ms ??
      summary.average_latency ??
      0
  );

  const totalRequests = Number(
    summary.total_requests ?? summary.requests ?? 0
  );

  const totalErrors = Number(summary.total_errors ?? summary.errors ?? 0);

  const totalInstances = Number(
    summary.average_instances ??
      summary.avg_instances ??
      summary.instances ??
      0
  );

  return (
    <div className="min-h-screen space-y-7 bg-slate-950 p-4 text-white md:p-8">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm text-blue-400">
            <BarChart3 size={17} />
            Performance / Analytics
          </div>

          <h1 className="text-3xl font-bold">Analytics</h1>

          <p className="mt-2 text-sm text-slate-400">
            Analyze infrastructure performance and historical system metrics.
          </p>
        </div>

        <button
          onClick={loadAnalytics}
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
              Analytics unavailable
            </p>
            <p className="mt-1 text-sm text-slate-400">{error}</p>
          </div>
        </div>
      )}

      {/* Summary metrics */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title="Average CPU"
          value={`${averageCpu.toFixed(1)}%`}
          subtitle="Average CPU utilization"
          icon={Cpu}
          color="blue"
        />

        <MetricCard
          title="Average Memory"
          value={`${averageMemory.toFixed(1)}%`}
          subtitle="Average memory utilization"
          icon={Database}
          color="purple"
        />

        <MetricCard
          title="Average Latency"
          value={`${averageLatency.toFixed(2)} ms`}
          subtitle="Average request response time"
          icon={Clock}
          color="orange"
        />

        <MetricCard
          title="Total Requests"
          value={totalRequests.toLocaleString()}
          subtitle="Recorded requests"
          icon={Activity}
          color="green"
        />
      </div>

      {/* Charts */}
      <div className="grid gap-5 xl:grid-cols-2">
        <ChartCard
          title="CPU Utilization"
          subtitle="Historical CPU usage percentage"
        >
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <defs>
                <linearGradient id="cpuGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} />
              <Tooltip contentStyle={tooltipStyle} />
              <Area
                type="monotone"
                dataKey="cpu"
                name="CPU %"
                stroke="#3b82f6"
                fill="url(#cpuGradient)"
                strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Memory Utilization"
          subtitle="Historical memory usage percentage"
        >
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <defs>
                <linearGradient id="memoryGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#a78bfa" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#a78bfa" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} />
              <Tooltip contentStyle={tooltipStyle} />
              <Area
                type="monotone"
                dataKey="memory"
                name="Memory %"
                stroke="#a78bfa"
                fill="url(#memoryGradient)"
                strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Request Latency"
          subtitle="Response time trend in milliseconds"
        >
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} />
              <Tooltip contentStyle={tooltipStyle} />
              <Line
                type="monotone"
                dataKey="latency"
                name="Latency (ms)"
                stroke="#f59e0b"
                strokeWidth={2}
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Requests and Errors"
          subtitle="Recorded request and error counts"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} />
              <Tooltip contentStyle={tooltipStyle} />
              <Legend />
              <Bar
                dataKey="requests"
                name="Requests"
                fill="#3b82f6"
                radius={[5, 5, 0, 0]}
              />
              <Bar
                dataKey="errors"
                name="Errors"
                fill="#ef4444"
                radius={[5, 5, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Instance Scaling"
          subtitle="Number of active instances over time"
        >
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} />
              <Tooltip contentStyle={tooltipStyle} />
              <Area
                type="stepAfter"
                dataKey="instances"
                name="Instances"
                stroke="#10b981"
                fill="#10b981"
                fillOpacity={0.15}
                strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Infrastructure Cost"
          subtitle="Recorded cost over time"
        >
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} />
              <Tooltip contentStyle={tooltipStyle} />
              <Area
                type="monotone"
                dataKey="cost"
                name="Cost ($)"
                stroke="#f97316"
                fill="#f97316"
                fillOpacity={0.12}
                strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      {/* Summary footer */}
      <div className="grid gap-5 md:grid-cols-3">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <p className="text-sm text-slate-400">Total Errors</p>
          <h3 className="mt-3 text-2xl font-bold text-red-400">
            {totalErrors.toLocaleString()}
          </h3>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <p className="text-sm text-slate-400">Average Instances</p>
          <h3 className="mt-3 text-2xl font-bold text-emerald-400">
            {totalInstances.toFixed(1)}
          </h3>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <p className="text-sm text-slate-400">Data Points</p>
          <h3 className="mt-3 text-2xl font-bold text-blue-400">
            {chartData.length}
          </h3>
        </div>
      </div>

      <div className="flex flex-col justify-between gap-2 text-xs text-slate-500 sm:flex-row">
        <span>
          Last updated: {lastUpdated ? lastUpdated.toLocaleTimeString() : "Not available"}
        </span>
        <span>Automatic refresh every 10 seconds</span>
      </div>
    </div>
  );
}
