
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Play,
  RefreshCw,
  Zap,
  TrendingUp,
  Gauge,
  Clock,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  BarChart3,
} from "lucide-react";
import { loadTestingAPI } from "../services/api";

function MetricCard({ title, value, subtitle, icon: Icon, color }) {
  const colors = {
    blue: "bg-blue-500/10 text-blue-400",
    green: "bg-emerald-500/10 text-emerald-400",
    red: "bg-red-500/10 text-red-400",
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

export default function LoadTesting() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  const [testConfig, setTestConfig] = useState({
    pattern: "steady",
    duration: 30,
    concurrency: 20,
    requests_per_second: 10,
  });

  const loadData = useCallback(async () => {
    try {
      const response = await loadTestingAPI.get();
      const result = response?.data ?? response;

      setData(result);
      setError("");
      setLastUpdated(new Date());
    } catch (err) {
      setError(
        err.response?.data?.message ||
          "Unable to retrieve load testing information."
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

  const updateConfig = (key, value) => {
    setTestConfig((current) => ({
      ...current,
      [key]: value,
    }));
  };

  const runTest = async (event) => {
    event.preventDefault();
    setError("");
    setSuccess("");
    setRunning(true);

    try {
      const response = await loadTestingAPI.run(testConfig);
      const result = response?.data ?? response;

      setData((current) => ({
        ...current,
        ...(result || {}),
        latest_result: result,
      }));

      setSuccess("Load test request completed successfully.");
      await loadData();
    } catch (err) {
      setError(
        err.response?.data?.message ||
          err.message ||
          "Load test failed. Check the backend service."
      );
    } finally {
      setRunning(false);
    }
  };

  const result = data?.latest_result || data?.results || data || {};

  const totalRequests = Number(
    result?.total_requests ?? result?.total ?? 0
  );

  const successfulRequests = Number(
    result?.successful_requests ?? result?.success ?? result?.successful ?? 0
  );

  const failedRequests = Number(
    result?.failed_requests ?? result?.failures ?? result?.failed ?? 0
  );

  const avgLatency = Number(
    result?.average_latency_ms ?? result?.avg_latency_ms ?? result?.avg_latency ?? 0
  );

  const p95 = Number(result?.p95_latency_ms ?? result?.p95_latency ?? 0);
  const rps = Number(result?.requests_per_second ?? result?.rps ?? 0);

  const errorRate = Number(
    result?.error_rate ??
      (totalRequests > 0 ? (failedRequests / totalRequests) * 100 : 0)
  );

  return (
    <div className="min-h-screen space-y-7 bg-slate-950 p-4 text-white md:p-8">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm text-blue-400">
            <Zap size={17} />
            Performance / Load Testing
          </div>
          <h1 className="text-3xl font-bold">Load Testing</h1>
          <p className="mt-2 text-sm text-slate-400">
            Generate workloads and evaluate SmartCloud performance.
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

      {/* Alerts */}
      {error && (
        <div className="flex items-start gap-3 rounded-xl border border-red-500/20 bg-red-500/10 p-4">
          <AlertTriangle className="mt-0.5 text-red-400" size={20} />
          <div>
            <p className="font-medium text-red-300">Operation Error</p>
            <p className="mt-1 text-sm text-slate-400">{error}</p>
          </div>
        </div>
      )}

      {success && (
        <div className="flex items-center gap-3 rounded-xl border border-emerald-500/20 bg-emerald-500/10 p-4 text-sm text-emerald-300">
          <CheckCircle2 size={19} />
          {success}
        </div>
      )}

      {/* Test configuration */}
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 lg:col-span-2">
          <div className="mb-6 flex items-center gap-3">
            <div className="rounded-xl bg-blue-500/10 p-3 text-blue-400">
              <Gauge size={22} />
            </div>
            <div>
              <h2 className="font-semibold">Configure Load Test</h2>
              <p className="mt-1 text-xs text-slate-500">
                Set workload parameters before execution.
              </p>
            </div>
          </div>

          <form onSubmit={runTest} className="space-y-6">
            <div>
              <label className="mb-3 block text-sm font-medium text-slate-300">
                Test Pattern
              </label>

              <div className="grid gap-3 sm:grid-cols-3">
                {[
                  {
                    value: "steady",
                    title: "Steady",
                    description: "Constant workload",
                    icon: Activity,
                  },
                  {
                    value: "ramp",
                    title: "Ramp",
                    description: "Gradual increase",
                    icon: TrendingUp,
                  },
                  {
                    value: "spike",
                    title: "Spike",
                    description: "Sudden traffic burst",
                    icon: Zap,
                  },
                ].map((pattern) => {
                  const Icon = pattern.icon;
                  const selected = testConfig.pattern === pattern.value;

                  return (
                    <button
                      key={pattern.value}
                      type="button"
                      onClick={() => updateConfig("pattern", pattern.value)}
                      className={`rounded-xl border p-4 text-left transition ${
                        selected
                          ? "border-blue-500 bg-blue-500/10"
                          : "border-slate-700 bg-slate-950 hover:border-slate-600"
                      }`}
                    >
                      <Icon
                        size={21}
                        className={selected ? "text-blue-400" : "text-slate-400"}
                      />
                      <p className="mt-3 font-semibold text-white">
                        {pattern.title}
                      </p>
                      <p className="mt-1 text-xs text-slate-500">
                        {pattern.description}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="grid gap-5 sm:grid-cols-2">
              <div>
                <label className="mb-2 block text-sm text-slate-300">
                  Duration (seconds)
                </label>
                <input
                  type="number"
                  min="1"
                  max="300"
                  value={testConfig.duration}
                  onChange={(e) =>
                    updateConfig("duration", Number(e.target.value))
                  }
                  className="w-full rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 text-white outline-none focus:border-blue-500"
                />
              </div>

              <div>
                <label className="mb-2 block text-sm text-slate-300">
                  Concurrency
                </label>
                <input
                  type="number"
                  min="1"
                  max="500"
                  value={testConfig.concurrency}
                  onChange={(e) =>
                    updateConfig("concurrency", Number(e.target.value))
                  }
                  className="w-full rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 text-white outline-none focus:border-blue-500"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="mb-2 block text-sm text-slate-300">
                  Target Requests Per Second
                </label>
                <input
                  type="number"
                  min="1"
                  max="1000"
                  value={testConfig.requests_per_second}
                  onChange={(e) =>
                    updateConfig("requests_per_second", Number(e.target.value))
                  }
                  className="w-full rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 text-white outline-none focus:border-blue-500"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={running}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-3.5 font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {running ? (
                <>
                  <RefreshCw size={18} className="animate-spin" />
                  Running Load Test...
                </>
              ) : (
                <>
                  <Play size={18} />
                  Start Load Test
                </>
              )}
            </button>
          </form>
        </div>

        {/* Pattern information */}
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
          <h2 className="font-semibold">Test Patterns</h2>

          <div className="mt-6 space-y-6">
            <div>
              <div className="flex items-center gap-2 text-blue-400">
                <Activity size={18} />
                <span className="text-sm font-semibold">Steady Load</span>
              </div>
              <p className="mt-2 text-xs leading-5 text-slate-500">
                Maintains a consistent request rate to measure normal system performance.
              </p>
            </div>

            <div>
              <div className="flex items-center gap-2 text-purple-400">
                <TrendingUp size={18} />
                <span className="text-sm font-semibold">Ramp Load</span>
              </div>
              <p className="mt-2 text-xs leading-5 text-slate-500">
                Gradually increases workload to identify scaling behavior and capacity limits.
              </p>
            </div>

            <div>
              <div className="flex items-center gap-2 text-orange-400">
                <Zap size={18} />
                <span className="text-sm font-semibold">Spike Load</span>
              </div>
              <p className="mt-2 text-xs leading-5 text-slate-500">
                Introduces sudden traffic increases to test burst handling and resilience.
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Results */}
      <div>
        <div className="mb-4">
          <h2 className="text-xl font-semibold">Test Results</h2>
          <p className="mt-1 text-sm text-slate-500">
            Performance statistics from the latest available test.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard
            title="Total Requests"
            value={totalRequests.toLocaleString()}
            subtitle="Requests generated"
            icon={BarChart3}
            color="blue"
          />
          <MetricCard
            title="Successful Requests"
            value={successfulRequests.toLocaleString()}
            subtitle="Completed successfully"
            icon={CheckCircle2}
            color="green"
          />
          <MetricCard
            title="Failed Requests"
            value={failedRequests.toLocaleString()}
            subtitle="Failed or timed out requests"
            icon={XCircle}
            color="red"
          />
          <MetricCard
            title="Requests / Second"
            value={rps.toFixed(2)}
            subtitle="Measured throughput"
            icon={Zap}
            color="orange"
          />
        </div>
      </div>

      {/* Latency and errors */}
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <p className="text-sm text-slate-400">Average Latency</p>
          <h3 className="mt-4 text-3xl font-bold">
            {avgLatency.toFixed(2)}
            <span className="ml-2 text-sm font-normal text-slate-500">ms</span>
          </h3>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <p className="text-sm text-slate-400">P95 Latency</p>
          <h3 className="mt-4 text-3xl font-bold">
            {p95.toFixed(2)}
            <span className="ml-2 text-sm font-normal text-slate-500">ms</span>
          </h3>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <p className="text-sm text-slate-400">Error Rate</p>
          <h3 className={`mt-4 text-3xl font-bold ${
            errorRate > 5 ? "text-red-400" : "text-emerald-400"
          }`}>
            {errorRate.toFixed(2)}%
          </h3>
        </div>
      </div>

      {/* Footer */}
      <div className="flex flex-col justify-between gap-2 text-xs text-slate-500 sm:flex-row">
        <span className="flex items-center gap-2">
          <Clock size={14} />
          Last updated: {lastUpdated ? lastUpdated.toLocaleTimeString() : "Not available"}
        </span>
        <span>Results refresh automatically every 5 seconds.</span>
      </div>
    </div>
  );
}
