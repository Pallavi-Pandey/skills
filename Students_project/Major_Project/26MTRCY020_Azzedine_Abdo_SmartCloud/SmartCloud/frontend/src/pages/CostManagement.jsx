
import { useEffect, useState } from "react";
import { costsAPI, budgetAPI } from "../services/api";
import {
  Wallet,
  TrendingUp,
  TrendingDown,
  DollarSign,
  Server,
  Cloud,
  RefreshCw,
  AlertTriangle,
  CircleDollarSign,
} from "lucide-react";

function StatCard({ title, value, subtitle, icon: Icon, color }) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-400">{title}</p>
        <div className={`rounded-xl bg-slate-800 p-3 ${color}`}>
          <Icon size={20} />
        </div>
      </div>
      <h2 className="mt-4 text-3xl font-bold text-white">{value}</h2>
      <p className="mt-2 text-xs text-slate-500">{subtitle}</p>
    </div>
  );
}

function ProgressBar({ value }) {
  const percentage = Math.min(100, Math.max(0, Number(value) || 0));

  return (
    <div className="h-3 overflow-hidden rounded-full bg-slate-800">
      <div
        className={`h-full rounded-full transition-all ${
          percentage >= 90
            ? "bg-red-500"
            : percentage >= 70
            ? "bg-amber-500"
            : "bg-cyan-500"
        }`}
        style={{ width: `${percentage}%` }}
      />
    </div>
  );
}

function money(value) {
  return `$${(Number(value) || 0).toFixed(4)}`;
}

export default function CostManagement() {
  const [costs, setCosts] = useState({});
  const [budget, setBudget] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadData = async () => {
    try {
      setError("");

      const [costResponse, budgetResponse] = await Promise.all([
        costsAPI.get(),
        budgetAPI.get(),
      ]);

      setCosts(costResponse.data || {});
      setBudget(budgetResponse.data || {});
    } catch (err) {
      setError(
        err.response?.data?.message ||
          "Unable to load cost information. Check backend connection."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();

    const interval = setInterval(loadData, 10000);
    return () => clearInterval(interval);
  }, []);

  const currentCost =
    costs.current_cost ??
    costs.estimated_cost ??
    costs.total_current_cost ??
    0;

  const totalCost =
    costs.total_cost ??
    costs.accumulated_cost ??
    0;

  const privateCost =
    costs.private_cost ??
    costs.private?.cost ??
    0;

  const publicCost =
    costs.public_cost ??
    costs.public?.cost ??
    0;

  const monthlyBudget =
    budget.monthly_budget ??
    budget.budget ??
    0;

  const spending =
    budget.current_spending ??
    budget.spending ??
    budget.total_spending ??
    totalCost;

  const usage = monthlyBudget > 0
    ? (Number(spending) / Number(monthlyBudget)) * 100
    : 0;

  const remaining = Math.max(
    0,
    Number(monthlyBudget) - Number(spending)
  );

  const publicInstances =
    costs.public_instances ??
    costs.public?.instances ??
    0;

  const privateInstances =
    costs.private_instances ??
    costs.private?.instances ??
    0;

  return (
    <div className="space-y-7 p-6 lg:p-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm text-cyan-400">FINANCIAL OVERVIEW</p>
          <h1 className="mt-2 text-3xl font-bold text-white">
            Cost Management
          </h1>
          <p className="mt-2 text-slate-400">
            Monitor infrastructure spending and cloud resource costs.
          </p>
        </div>

        <button
          onClick={loadData}
          className="flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-white hover:bg-slate-800"
        >
          <RefreshCw size={17} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">
          <AlertTriangle size={20} />
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-10 text-center text-slate-400">
          Loading cost information...
        </div>
      ) : (
        <>
          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              title="Current Estimated Cost"
              value={money(currentCost)}
              subtitle="Current infrastructure cost"
              icon={DollarSign}
              color="text-cyan-400"
            />

            <StatCard
              title="Accumulated Cost"
              value={money(totalCost)}
              subtitle="Recorded infrastructure spending"
              icon={Wallet}
              color="text-purple-400"
            />

            <StatCard
              title="Private Cloud Cost"
              value={money(privateCost)}
              subtitle={`${privateInstances} private instances`}
              icon={Server}
              color="text-blue-400"
            />

            <StatCard
              title="Public Cloud Cost"
              value={money(publicCost)}
              subtitle={`${publicInstances} public instances`}
              icon={Cloud}
              color="text-amber-400"
            />
          </div>

          <div className="grid gap-6 xl:grid-cols-3">
            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-6 xl:col-span-2">
              <div className="flex items-center gap-3">
                <div className="rounded-xl bg-cyan-500/10 p-3 text-cyan-400">
                  <CircleDollarSign size={23} />
                </div>
                <div>
                  <h2 className="font-semibold text-white">
                    Monthly Budget
                  </h2>
                  <p className="text-sm text-slate-500">
                    Budget consumption overview
                  </p>
                </div>
              </div>

              <div className="mt-8 flex flex-wrap items-end justify-between gap-4">
                <div>
                  <p className="text-sm text-slate-400">Current Spending</p>
                  <h3 className="mt-2 text-3xl font-bold text-white">
                    {money(spending)}
                  </h3>
                </div>

                <div className="text-right">
                  <p className="text-sm text-slate-400">Monthly Budget</p>
                  <h3 className="mt-2 text-2xl font-bold text-white">
                    {money(monthlyBudget)}
                  </h3>
                </div>
              </div>

              <div className="mt-6">
                <ProgressBar value={usage} />
                <div className="mt-3 flex justify-between text-sm">
                  <span className="text-slate-400">
                    {usage.toFixed(1)}% used
                  </span>
                  <span className="text-emerald-400">
                    {money(remaining)} remaining
                  </span>
                </div>
              </div>

              {monthlyBudget <= 0 && (
                <p className="mt-4 text-sm text-amber-400">
                  No monthly budget is configured.
                </p>
              )}
            </div>

            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-6">
              <h2 className="font-semibold text-white">
                Budget Status
              </h2>

              <div className="mt-6 flex items-center gap-3">
                {usage >= 90 ? (
                  <AlertTriangle className="text-red-400" size={24} />
                ) : usage >= 70 ? (
                  <TrendingUp className="text-amber-400" size={24} />
                ) : (
                  <TrendingDown className="text-emerald-400" size={24} />
                )}

                <div>
                  <p className="font-medium text-white">
                    {usage >= 90
                      ? "Critical Spending"
                      : usage >= 70
                      ? "Budget Warning"
                      : "Healthy Spending"}
                  </p>
                  <p className="text-xs text-slate-500">
                    Based on reported spending
                  </p>
                </div>
              </div>

              <div className="mt-7 space-y-4">
                <div className="flex justify-between text-sm">
                  <span className="text-slate-400">Budget Usage</span>
                  <span className="text-white">{usage.toFixed(1)}%</span>
                </div>

                <div className="flex justify-between text-sm">
                  <span className="text-slate-400">Remaining</span>
                  <span className="text-white">{money(remaining)}</span>
                </div>

                <div className="flex justify-between text-sm">
                  <span className="text-slate-400">Currency</span>
                  <span className="text-white">USD</span>
                </div>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900 p-6">
            <h2 className="text-lg font-semibold text-white">
              Infrastructure Cost Breakdown
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Cost distribution between private and public cloud resources.
            </p>

            <div className="mt-7 space-y-6">
              <div>
                <div className="mb-2 flex justify-between">
                  <span className="text-sm text-slate-300">
                    Private Cloud
                  </span>
                  <span className="text-sm font-semibold text-white">
                    {money(privateCost)}
                  </span>
                </div>
                <ProgressBar
                  value={
                    Number(privateCost) + Number(publicCost) > 0
                      ? (Number(privateCost) /
                          (Number(privateCost) + Number(publicCost))) * 100
                      : 0
                  }
                />
              </div>

              <div>
                <div className="mb-2 flex justify-between">
                  <span className="text-sm text-slate-300">
                    Public Cloud / Bursting
                  </span>
                  <span className="text-sm font-semibold text-white">
                    {money(publicCost)}
                  </span>
                </div>
                <ProgressBar
                  value={
                    Number(privateCost) + Number(publicCost) > 0
                      ? (Number(publicCost) /
                          (Number(privateCost) + Number(publicCost))) * 100
                      : 0
                  }
                />
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

