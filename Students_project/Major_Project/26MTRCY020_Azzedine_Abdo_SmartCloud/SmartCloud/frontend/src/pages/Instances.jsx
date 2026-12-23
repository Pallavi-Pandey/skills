
import { useCallback, useEffect, useState } from "react";
import {
  Server,
  Plus,
  RefreshCw,
  Trash2,
  Activity,
  ShieldCheck,
  AlertTriangle,
  X,
  Globe,
  Cpu,
  Network,
} from "lucide-react";

import { instancesAPI } from "../services/api";

function StatusBadge({ healthy }) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium ${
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
      {healthy ? "Healthy" : "Unhealthy"}
    </span>
  );
}

function getHealthy(server) {
  return server.healthy === true || server.status === "healthy";
}

function StatCard({ title, value, icon: Icon, color }) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-400">{title}</p>
        <Icon size={21} className={color} />
      </div>
      <p className="mt-3 text-3xl font-bold text-white">{value}</p>
    </div>
  );
}

const INITIAL_FORM = {
  server_id: "",
  url: "",
  weight: 1,
  pool: "private",
};

export default function Instances() {
  const [servers, setServers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [showModal, setShowModal] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState("");
  const [form, setForm] = useState(INITIAL_FORM);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadServers = useCallback(async (manual = false) => {
    if (manual) setRefreshing(true);

    try {
      const data = await instancesAPI.getAll();

      const list = Array.isArray(data)
        ? data
        : data.instances || data.servers || [];

      setServers(list);
      setError("");
    } catch (err) {
      setError(err.message || "Unable to load server instances.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadServers();

    const interval = setInterval(() => {
      loadServers();
    }, 5000);

    return () => clearInterval(interval);
  }, [loadServers]);

  const updateForm = (field, value) => {
    setForm((previous) => ({
      ...previous,
      [field]: value,
    }));
  };

  const handleAddServer = async (event) => {
    event.preventDefault();

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await instancesAPI.add({
        server_id: form.server_id.trim(),
        url: form.url.trim(),
        weight: Number(form.weight),
        pool: form.pool,
      });

      setForm(INITIAL_FORM);
      setShowModal(false);
      setSuccess("Server registered successfully.");

      await loadServers();
    } catch (err) {
      setError(err.message || "Unable to register server.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (serverId) => {
    const confirmed = window.confirm(
      `Are you sure you want to remove ${serverId}?`
    );

    if (!confirmed) return;

    setDeleting(serverId);
    setError("");
    setSuccess("");

    try {
      await instancesAPI.delete(serverId);

      setSuccess(`${serverId} removed from the registry.`);
      await loadServers();
    } catch (err) {
      setError(err.message || "Unable to remove server.");
    } finally {
      setDeleting("");
    }
  };

  const healthyCount = servers.filter(getHealthy).length;
  const unhealthyCount = servers.length - healthyCount;

  return (
    <div className="min-h-screen space-y-7 bg-slate-950 p-5 text-white md:p-8">

      {/* Header */}
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm text-slate-400">
            <Server size={16} className="text-cyan-400" />
            SmartCloud
            <span className="text-slate-600">/</span>
            Instances
          </div>

          <h1 className="text-3xl font-bold">
            Server Instances
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            Manage backend servers and monitor their availability.
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <button
            onClick={() => loadServers(true)}
            disabled={refreshing}
            className="flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-slate-300 hover:border-slate-500 disabled:opacity-50"
          >
            <RefreshCw
              size={16}
              className={refreshing ? "animate-spin" : ""}
            />
            Refresh
          </button>

          <button
            onClick={() => {
              setError("");
              setSuccess("");
              setShowModal(true);
            }}
            className="flex items-center gap-2 rounded-xl bg-cyan-500 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-400"
          >
            <Plus size={17} />
            Add Instance
          </button>
        </div>
      </div>

      {/* Alerts */}
      {error && (
        <div className="flex items-center gap-3 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          <AlertTriangle size={19} />
          {error}
        </div>
      )}

      {success && (
        <div className="flex items-center gap-3 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm text-emerald-300">
          <ShieldCheck size={19} />
          {success}
        </div>
      )}

      {/* Statistics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard
          title="Total Instances"
          value={servers.length}
          icon={Server}
          color="text-cyan-400"
        />

        <StatCard
          title="Healthy Instances"
          value={healthyCount}
          icon={ShieldCheck}
          color="text-emerald-400"
        />

        <StatCard
          title="Unhealthy Instances"
          value={unhealthyCount}
          icon={AlertTriangle}
          color="text-rose-400"
        />
      </div>

      {/* Instance Table */}
      <section className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 p-5">
          <div>
            <h2 className="text-lg font-semibold">
              Registered Instances
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Live information from the server registry.
            </p>
          </div>

          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Activity size={15} className="text-cyan-400" />
            Auto refresh: 5 seconds
          </div>
        </div>

        {loading ? (
          <div className="flex min-h-56 flex-col items-center justify-center gap-3 text-slate-400">
            <RefreshCw size={25} className="animate-spin text-cyan-400" />
            <p className="text-sm">Loading instances...</p>
          </div>
        ) : servers.length === 0 ? (
          <div className="flex min-h-64 flex-col items-center justify-center p-8 text-center">
            <Server size={38} className="mb-4 text-slate-600" />
            <h3 className="font-semibold text-white">
              No instances found
            </h3>
            <p className="mt-2 max-w-sm text-sm text-slate-500">
              No backend servers are currently registered in the registry.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[850px] text-left">
              <thead className="bg-slate-950/60 text-xs uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-4 font-medium">Instance</th>
                  <th className="px-5 py-4 font-medium">Endpoint</th>
                  <th className="px-5 py-4 font-medium">Pool</th>
                  <th className="px-5 py-4 font-medium">Weight</th>
                  <th className="px-5 py-4 font-medium">Connections</th>
                  <th className="px-5 py-4 font-medium">Status</th>
                  <th className="px-5 py-4 text-right font-medium">Action</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-800">
                {servers.map((server, index) => {
                  const healthy = getHealthy(server);
                  const id = server.id || server.server_id;

                  return (
                    <tr
                      key={id || index}
                      className="transition hover:bg-slate-800/40"
                    >
                      <td className="px-5 py-4">
                        <div className="flex items-center gap-3">
                          <div className="rounded-xl bg-slate-800 p-2.5">
                            <Server size={18} className="text-cyan-400" />
                          </div>

                          <div>
                            <p className="text-sm font-semibold text-white">
                              {id || `Instance ${index + 1}`}
                            </p>
                            <p className="mt-1 text-xs text-slate-500">
                              Backend server
                            </p>
                          </div>
                        </div>
                      </td>

                      <td className="px-5 py-4 text-sm text-slate-400">
                        <span className="flex items-center gap-2">
                          <Globe size={14} />
                          {server.url || "—"}
                        </span>
                      </td>

                      <td className="px-5 py-4">
                        <span className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs text-slate-300">
                          {server.pool || "private"}
                        </span>
                      </td>

                      <td className="px-5 py-4 text-sm text-slate-300">
                        {server.weight ?? 1}
                      </td>

                      <td className="px-5 py-4 text-sm text-slate-300">
                        <span className="flex items-center gap-2">
                          <Network size={14} className="text-slate-500" />
                          {server.connections ?? 0}
                        </span>
                      </td>

                      <td className="px-5 py-4">
                        <StatusBadge healthy={healthy} />
                      </td>

                      <td className="px-5 py-4 text-right">
                        <button
                          onClick={() => handleDelete(id)}
                          disabled={!id || deleting === id}
                          title="Remove instance"
                          className="rounded-lg p-2.5 text-slate-500 transition hover:bg-rose-500/10 hover:text-rose-400 disabled:opacity-40"
                        >
                          {deleting === id ? (
                            <RefreshCw size={17} className="animate-spin" />
                          ) : (
                            <Trash2 size={17} />
                          )}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Add Instance Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl border border-slate-700 bg-slate-900 shadow-2xl">

            <div className="flex items-center justify-between border-b border-slate-800 p-5">
              <div>
                <h2 className="text-lg font-bold">
                  Register New Instance
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  Add a backend server to the registry.
                </p>
              </div>

              <button
                onClick={() => setShowModal(false)}
                className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X size={20} />
              </button>
            </div>

            <form onSubmit={handleAddServer} className="space-y-5 p-5">

              <div>
                <label className="mb-2 block text-sm font-medium text-slate-300">
                  Instance ID
                </label>
                <input
                  required
                  value={form.server_id}
                  onChange={(event) =>
                    updateForm("server_id", event.target.value)
                  }
                  placeholder="server-3"
                  className="w-full rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 text-sm text-white outline-none transition focus:border-cyan-500"
                />
              </div>

              <div>
                <label className="mb-2 block text-sm font-medium text-slate-300">
                  Server URL
                </label>
                <input
                  required
                  type="url"
                  value={form.url}
                  onChange={(event) =>
                    updateForm("url", event.target.value)
                  }
                  placeholder="http://127.0.0.1:8003"
                  className="w-full rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 text-sm text-white outline-none transition focus:border-cyan-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="mb-2 block text-sm font-medium text-slate-300">
                    Weight
                  </label>
                  <input
                    required
                    type="number"
                    min="1"
                    max="100"
                    value={form.weight}
                    onChange={(event) =>
                      updateForm("weight", event.target.value)
                    }
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 text-sm text-white outline-none focus:border-cyan-500"
                  />
                </div>

                <div>
                  <label className="mb-2 block text-sm font-medium text-slate-300">
                    Instance Pool
                  </label>
                  <select
                    value={form.pool}
                    onChange={(event) =>
                      updateForm("pool", event.target.value)
                    }
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-4 py-3 text-sm text-white outline-none focus:border-cyan-500"
                  >
                    <option value="private">Private</option>
                    <option value="public">Public</option>
                  </select>
                </div>
              </div>

              <div className="flex justify-end gap-3 border-t border-slate-800 pt-5">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="rounded-xl border border-slate-700 px-4 py-3 text-sm text-slate-300 hover:bg-slate-800"
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  disabled={saving}
                  className="flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
                >
                  {saving && (
                    <RefreshCw size={16} className="animate-spin" />
                  )}
                  {saving ? "Registering..." : "Register Instance"}
                </button>
              </div>

            </form>
          </div>
        </div>
      )}
    </div>
  );
}
