
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ArrowDown,
  ArrowUp,
  Cpu,
  RefreshCw,
  Server,
  Settings2,
  Zap,
  ShieldCheck,
  AlertTriangle,
  Clock,
} from "lucide-react";

import { autoscalingAPI } from "../services/api";

function Metric({ title, value, suffix = "", icon: Icon, color }) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
      <div className="flex items-center justify-between">
        <span className="text-sm text-slate-400">{title}</span>
        <Icon size={21} className={color} />
      </div>
      <p className="mt-3 text-3xl font-bold text-white">
        {value ?? "—"}<span className="ml-1 text-sm text-slate-400">{suffix}</span>
      </p>
    </div>
  );
}

function Progress({ label, value, color }) {
  const percentage = Math.max(0, Math.min(100, Number(value) || 0));

  return (
    <div>
      <div className="mb-2 flex justify-between text-sm">
        <span className="text-slate-400">{label}</span>
        <span className="font-semibold text-white">{percentage.toFixed(1)}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-800">
        <div
          className={`h-full rounded-full transition-all ${color}`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}

export default function AutoScaling() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const loadData = useCallback(async (manual = false) => {
    if (manual) setRefreshing(true);

    try {
      const result = await autoscalingAPI.get();
      setData(result);
      setError("");
    } catch (err) {
      setError(err.message || "Unable to retrieve auto-scaling status.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    const interval = setInterval(() => loadData(), 5000);
    return () => clearInterval(interval);
  }, [loadData]);

  const config = data?.config || data?.configuration || {};
  const status = data?.status || data || {};

  const cpu = Number(
    status.cpu_usage ?? status.cpu_percent ?? status.current_cpu ?? 0
  );

  const instances = Number(
    status.current_instances ?? status.instance_count ?? 0
  );

  const minimum = Number(config.min_instances ?? status.min_instances ?? 2);
  const maximum = Number(config.max_instances ?? status.max_instances ?? 5);

  const engineRunning =
    status.running === true ||
    status.enabled === true ||
    status.active === true;

  const scalingAction =
    status.last_action ||
    status.scaling_action ||
    "No recent scaling action";

  return (
    <div className="min-h-screen space-y-7 bg-slate-950 p-5 text-white md:p-8">

      {/* Header */}
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm text-slate-400">
            <Activity size={16} className="text-cyan-400" />
            SmartCloud / Auto Scaling
          </div>
          <h1 className="text-3xl font-bold">Auto Scaling</h1>
          <p className="mt-2 text-sm text-slate-400">
            Automatically adjust cloud capacity according to workload.
          </p>
        </div>

        <button
          onClick={() => loadData(true)}
          disabled={refreshing}
          className="flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-slate-300 hover:border-cyan-500/50 disabled:opacity-50"
        >
          <RefreshCw size={16} className={refreshing ? "animate-spin" : ""} />
          Refresh
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-300">
          <AlertTriangle size={19} className="shrink-0" />
          <div>
            <p className="font-semibold">Auto Scaling service unavailable</p>
            <p className="mt-1">{error}</p>
            <p className="mt-2 text-xs text-slate-400">
              The AutoScaler engine must be connected to the backend API.
            </p>
          </div>
        </div>
      )}

      {loading ? (
        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-12 text-center">
          <RefreshCw className="mx-auto animate-spin text-cyan-400" size={28} />
          <p className="mt-4 text-sm text-slate-400">Loading scaling metrics...</p>
        </div>
      ) : (
        <>
          {/* Engine Status */}
          <div className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-800 bg-slate-900 p-6 md:flex-row md:items-center">
            <div className="flex items-center gap-4">
              <div className="rounded-xl bg-cyan-500/10 p-3 text-cyan-400">
                <Zap size={25} />
              </div>
              <div>
                <h2 className="font-semibold">Auto Scaling Engine</h2>
                <p className="mt-1 text-sm text-slate-400">
                  {engineRunning
                    ? "The engine reports that it is active."
                    : "The engine is not confirmed as running."}
                </p>
              </div>
            </div>

            <span className={`w-fit rounded-full px-4 py-2 text-xs font-semibold ${
              engineRunning
                ? "bg-emerald-500/10 text-emerald-400"
                : "bg-slate-800 text-slate-400"
            }`}>
              {engineRunning ? "ACTIVE" : "NOT CONFIRMED"}
            </span>
          </div>

          {/* Metrics */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Metric
              title="CPU Utilization"
              value={cpu.toFixed(1)}
              suffix="%"
              icon={Cpu}
              color="text-cyan-400"
            />
            <Metric
              title="Current Instances"
              value={instances}
              icon={Server}
              color="text-violet-400"
            />
            <Metric
              title="Minimum Instances"
              value={minimum}
              icon={ShieldCheck}
              color="text-emerald-400"
            />
            <Metric
              title="Maximum Instances"
              value={maximum}
              icon={Activity}
              color="text-amber-400"
            />
          </div>

          {/* Scaling Details */}
          <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">

            <section className="rounded-2xl border border-slate-800 bg-slate-900 p-6">
              <h2 className="text-lg font-semibold">Resource Utilization</h2>
              <p className="mt-1 text-xs text-slate-500">
                CPU utilization reported by the scaling engine.
              </p>

              <div className="mt-8">
                <Progress
                  label="CPU Usage"
                  value={cpu}
                  color={cpu >= 70 ? "bg-amber-400" : "bg-cyan-400"}
                />
              </div>

              <div className="mt-8 rounded-xl border border-slate-800 bg-slate-950 p-4">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-slate-400">
                    Scaling Capacity
                  </span>
                  <span className="text-sm font-semibold text-white">
                    {instances} / {maximum}
                  </span>
                </div>

                <div className="mt-3 flex gap-1.5">
                  {Array.from({ length: Math.min(maximum, 20) }).map((_, index) => (
                    <div
                      key={index}
                      className={`h-3 flex-1 rounded-sm ${
                        index < instances ? "bg-cyan-400" : "bg-slate-800"
                      }`}
                    />
                  ))}
                </div>
              </div>
            </section>

            <section className="rounded-2xl border border-slate-800 bg-slate-900 p-6">
              <h2 className="text-lg font-semibold">Scaling Configuration</h2>
              <p className="mt-1 text-xs text-slate-500">
                Thresholds currently reported by the backend.
              </p>

              <div className="mt-6 space-y-5">
                <div className="flex items-center justify-between border-b border-slate-800 pb-4">
                  <div className="flex items-center gap-3">
                    <ArrowUp className="text-amber-400" size={19} />
                    <div>
                      <p className="text-sm font-medium">Scale Out Threshold</p>
                      <p className="mt-1 text-xs text-slate-500">
                        Trigger scale-out above this CPU level
                      </p>
                    </div>
                  </div>
                  <span className="font-semibold text-white">
                    {config.scale_out_threshold ?? "—"}%
                  </span>
                </div>

                <div className="flex items-center justify-between border-b border-slate-800 pb-4">
                  <div className="flex items-center gap-3">
                    <ArrowDown className="text-emerald-400" size={19} />
                    <div>
                      <p className="text-sm font-medium">Scale In Threshold</p>
                      <p className="mt-1 text-xs text-slate-500">
                        Trigger scale-in below this CPU level
                      </p>
                    </div>
                  </div>
                  <span className="font-semibold text-white">
                    {config.scale_in_threshold ?? "—"}%
                  </span>
                </div>

                <div className="flex items-center justify-between border-b border-slate-800 pb-4">
                  <div className="flex items-center gap-3">
                    <Clock className="text-violet-400" size={19} />
                    <div>
                      <p className="text-sm font-medium">Evaluation Period</p>
                      <p className="mt-1 text-xs text-slate-500">
                        Required sustained threshold duration
                      </p>
                    </div>
                  </div>
                  <span className="font-semibold text-white">
                    {config.evaluation_period ?? "—"} s
                  </span>
                </div>

                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <RefreshCw className="text-cyan-400" size={19} />
                    <div>
                      <p className="text-sm font-medium">Cooldown</p>
                      <p className="mt-1 text-xs text-slate-500">
                        Minimum wait between scaling actions
                      </p>
                    </div>
                  </div>
                  <span className="font-semibold text-white">
                    {config.cooldown ?? "—"} s
                  </span>
                </div>
              </div>
            </section>
          </div>

          {/* Last Action */}
          <section className="rounded-2xl border border-slate-800 bg-slate-900 p-6">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-violet-500/10 p-3 text-violet-400">
                <Activity size={22} />
              </div>
              <div>
                <h2 className="font-semibold">Latest Scaling Activity</h2>
                <p className="mt-1 text-sm text-slate-400">
                  {scalingAction}
                </p>
              </div>
            </div>

            <p className="mt-5 text-xs text-slate-500">
              Last scaling time: {status.last_scaling_time || "Not reported"}
            </p>
          </section>

          {/* Engine Notice */}
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 text-xs leading-6 text-slate-400">
            <Settings2 size={15} className="mr-2 inline text-cyan-400" />
            This page is currently read-only. Scaling controls will be enabled
            after the AutoScaler engine and Docker instance manager are connected
            to the backend.
          </div>
        </>
      )}
    </div>
  );
}
