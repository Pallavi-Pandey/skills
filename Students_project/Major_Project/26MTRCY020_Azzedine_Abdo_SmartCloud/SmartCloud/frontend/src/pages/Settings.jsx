
import { useEffect, useState } from "react";
import { settingsAPI } from "../services/api";
import {
  Settings as SettingsIcon,
  RefreshCw,
  Save,
  Server,
  Activity,
  Cloud,
  Shield,
  AlertTriangle,
  CheckCircle2,
} from "lucide-react";

function Section({ title, description, icon: Icon, children }) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900 p-6">
      <div className="mb-6 flex items-center gap-3">
        <div className="rounded-xl bg-cyan-500/10 p-3 text-cyan-400">
          <Icon size={21} />
        </div>
        <div>
          <h2 className="font-semibold text-white">{title}</h2>
          <p className="mt-1 text-sm text-slate-500">{description}</p>
        </div>
      </div>
      {children}
    </section>
  );
}

function Field({ label, value, onChange, type = "number", min, max, step }) {
  return (
    <label className="block">
      <span className="mb-2 block text-sm text-slate-400">{label}</span>
      <input
        type={type}
        value={value ?? ""}
        min={min}
        max={max}
        step={step}
        onChange={(event) =>
          onChange(
            type === "number"
              ? Number(event.target.value)
              : event.target.value
          )
        }
        className="w-full rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 text-white outline-none transition focus:border-cyan-500"
      />
    </label>
  );
}

function Toggle({ label, description, checked, onChange }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <div>
        <p className="text-sm font-medium text-white">{label}</p>
        <p className="mt-1 text-xs text-slate-500">{description}</p>
      </div>

      <button
        type="button"
        onClick={() => onChange(!checked)}
        aria-pressed={Boolean(checked)}
        className={`relative h-7 w-12 shrink-0 rounded-full transition ${
          checked ? "bg-cyan-500" : "bg-slate-700"
        }`}
      >
        <span
          className={`absolute top-1 h-5 w-5 rounded-full bg-white transition ${
            checked ? "left-6" : "left-1"
          }`}
        />
      </button>
    </div>
  );
}

export default function Settings() {
  const [settings, setSettings] = useState({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadSettings = async () => {
    try {
      setError("");
      const response = await settingsAPI.get();
      setSettings(response.data || {});
    } catch (err) {
      setError(
        err.response?.data?.message ||
          "Unable to load system settings."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const updateField = (section, field, value) => {
    setSettings((previous) => ({
      ...previous,
      [section]: {
        ...(previous[section] || {}),
        [field]: value,
      },
    }));
    setMessage("");
  };

  const saveSection = async (section) => {
    try {
      setSaving(true);
      setError("");
      setMessage("");

      await settingsAPI.updateSection(
        section,
        settings[section] || {}
      );

      setMessage(`${section} settings saved successfully.`);
    } catch (err) {
      setError(
        err.response?.data?.message ||
          `Failed to save ${section} settings.`
      );
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="p-8 text-center text-slate-400">
        Loading system settings...
      </div>
    );
  }

  const autoscaling = settings.autoscaling || {};
  const loadBalancer = settings.load_balancer || {};
  const bursting = settings.cloud_bursting || {};
  const health = settings.health_monitoring || {};
  const rolling = settings.rolling_updates || {};

  return (
    <div className="space-y-7 p-6 lg:p-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm text-cyan-400">SYSTEM CONFIGURATION</p>
          <h1 className="mt-2 text-3xl font-bold text-white">
            Settings
          </h1>
          <p className="mt-2 text-slate-400">
            Configure SmartCloud infrastructure and system behavior.
          </p>
        </div>

        <button
          onClick={loadSettings}
          className="flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-white hover:bg-slate-800"
        >
          <RefreshCw size={17} />
          Reload
        </button>
      </div>

      {message && (
        <div className="flex items-center gap-3 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm text-emerald-300">
          <CheckCircle2 size={19} />
          {message}
        </div>
      )}

      {error && (
        <div className="flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">
          <AlertTriangle size={19} />
          {error}
        </div>
      )}

      <Section
        title="Load Balancer"
        description="Configure request distribution behavior."
        icon={Server}
      >
        <div className="grid gap-5 md:grid-cols-2">
          <label>
            <span className="mb-2 block text-sm text-slate-400">
              Balancing Algorithm
            </span>
            <select
              value={loadBalancer.algorithm || "round_robin"}
              onChange={(e) =>
                updateField("load_balancer", "algorithm", e.target.value)
              }
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 text-white"
            >
              <option value="round_robin">Round Robin</option>
              <option value="least_connections">Least Connections</option>
              <option value="weighted_round_robin">Weighted</option>
            </select>
          </label>

          <Field
            label="Request Timeout (seconds)"
            value={loadBalancer.request_timeout ?? 10}
            onChange={(value) =>
              updateField("load_balancer", "request_timeout", value)
            }
            min={1}
            max={120}
          />
        </div>

        <div className="mt-6 flex justify-end">
          <button
            onClick={() => saveSection("load_balancer")}
            disabled={saving}
            className="flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <Save size={17} /> Save Load Balancer
          </button>
        </div>
      </Section>

      <Section
        title="Auto Scaling"
        description="Configure automatic instance scaling thresholds."
        icon={Activity}
      >
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          <Field
            label="Minimum Instances"
            value={autoscaling.min_instances ?? 2}
            min={1}
            onChange={(v) => updateField("autoscaling", "min_instances", v)}
          />
          <Field
            label="Maximum Instances"
            value={autoscaling.max_instances ?? 5}
            min={1}
            onChange={(v) => updateField("autoscaling", "max_instances", v)}
          />
          <Field
            label="Scale Out Threshold (%)"
            value={autoscaling.scale_out_threshold ?? 70}
            min={1}
            max={100}
            onChange={(v) => updateField("autoscaling", "scale_out_threshold", v)}
          />
          <Field
            label="Scale In Threshold (%)"
            value={autoscaling.scale_in_threshold ?? 30}
            min={0}
            max={100}
            onChange={(v) => updateField("autoscaling", "scale_in_threshold", v)}
          />
          <Field
            label="Evaluation Period (seconds)"
            value={autoscaling.evaluation_period ?? 10}
            min={1}
            onChange={(v) => updateField("autoscaling", "evaluation_period", v)}
          />
          <Field
            label="Cooldown (seconds)"
            value={autoscaling.cooldown ?? 30}
            min={0}
            onChange={(v) => updateField("autoscaling", "cooldown", v)}
          />
        </div>

        <div className="mt-6 flex justify-end">
          <button
            onClick={() => saveSection("autoscaling")}
            disabled={saving}
            className="flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <Save size={17} /> Save Auto Scaling
          </button>
        </div>
      </Section>

      <Section
        title="Cloud Bursting"
        description="Configure public cloud capacity and bursting costs."
        icon={Cloud}
      >
        <div className="space-y-6">
          <Toggle
            label="Enable Cloud Bursting"
            description="Allow additional public instances when private capacity is exhausted."
            checked={bursting.enabled ?? true}
            onChange={(v) => updateField("cloud_bursting", "enabled", v)}
          />

          <div className="grid gap-5 md:grid-cols-2">
            <Field
              label="Maximum Public Instances"
              value={bursting.public_max_instances ?? 3}
              min={0}
              onChange={(v) =>
                updateField("cloud_bursting", "public_max_instances", v)
              }
            />
            <Field
              label="Public Instance Cost (USD/hour)"
              value={bursting.public_instance_cost ?? 0.05}
              min={0}
              step={0.001}
              onChange={(v) =>
                updateField("cloud_bursting", "public_instance_cost", v)
              }
            />
          </div>
        </div>

        <div className="mt-6 flex justify-end">
          <button
            onClick={() => saveSection("cloud_bursting")}
            disabled={saving}
            className="flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <Save size={17} /> Save Bursting
          </button>
        </div>
      </Section>

      <Section
        title="Health Monitoring"
        description="Configure instance health-check behavior."
        icon={Shield}
      >
        <div className="grid gap-5 md:grid-cols-2">
          <Field
            label="Check Interval (seconds)"
            value={health.check_interval ?? 5}
            min={1}
            onChange={(v) => updateField("health_monitoring", "check_interval", v)}
          />
          <Field
            label="Request Timeout (seconds)"
            value={health.request_timeout ?? 3}
            min={1}
            onChange={(v) => updateField("health_monitoring", "request_timeout", v)}
          />
          <Field
            label="Failure Threshold"
            value={health.failure_threshold ?? 2}
            min={1}
            onChange={(v) => updateField("health_monitoring", "failure_threshold", v)}
          />
          <Field
            label="Recovery Threshold"
            value={health.recovery_threshold ?? 2}
            min={1}
            onChange={(v) => updateField("health_monitoring", "recovery_threshold", v)}
          />
        </div>

        <div className="mt-6 flex justify-end">
          <button
            onClick={() => saveSection("health_monitoring")}
            disabled={saving}
            className="flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <Save size={17} /> Save Health Settings
          </button>
        </div>
      </Section>

      <Section
        title="Rolling Updates"
        description="Configure safe deployment and replacement behavior."
        icon={RefreshCw}
      >
        <div className="grid gap-5 md:grid-cols-2">
          <Field
            label="Batch Size"
            value={rolling.batch_size ?? 1}
            min={1}
            onChange={(v) => updateField("rolling_updates", "batch_size", v)}
          />
          <Field
            label="Health Wait Timeout (seconds)"
            value={rolling.health_wait_timeout ?? 30}
            min={1}
            onChange={(v) => updateField("rolling_updates", "health_wait_timeout", v)}
          />
          <Field
            label="Drain Timeout (seconds)"
            value={rolling.drain_timeout ?? 60}
            min={1}
            onChange={(v) => updateField("rolling_updates", "drain_timeout", v)}
          />
          <Field
            label="Batch Delay (seconds)"
            value={rolling.batch_delay ?? 2}
            min={0}
            onChange={(v) => updateField("rolling_updates", "batch_delay", v)}
          />
        </div>

        <div className="mt-6 flex items-center justify-between gap-4">
          <Toggle
            label="Rollback on Failure"
            description="Restore the previous instance if an update fails."
            checked={rolling.rollback_on_failure ?? true}
            onChange={(v) =>
              updateField("rolling_updates", "rollback_on_failure", v)
            }
          />
          <button
            onClick={() => saveSection("rolling_updates")}
            disabled={saving}
            className="flex shrink-0 items-center gap-2 rounded-xl bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <Save size={17} /> Save Updates
          </button>
        </div>
      </Section>

      <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4 text-sm text-amber-300">
        <AlertTriangle size={17} className="mr-2 inline" />
        Settings are saved through the backend API. Changes to runtime services
        take effect only when those services are connected to the settings manager.
      </div>
    </div>
  );
}
