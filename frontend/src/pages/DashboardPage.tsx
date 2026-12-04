import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { MetricCard } from '../components/MetricCard'
import { RiskBadge } from '../components/RiskBadge'
import { StatusBadge } from '../components/StatusBadge'
import { api } from '../services/api'
import type { MetricsData } from '../types'

const RISK_COLORS: Record<string, string> = {
  Low: '#10b981',
  Medium: '#f59e0b',
  High: '#f97316',
  Critical: '#e11d48',
}

export const DashboardPage: React.FC = () => {
  const [metrics, setMetrics] = useState<MetricsData | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.getMetrics().then(setMetrics).catch((e) => setError(e.message))
  }, [])

  if (error) {
    return <div className="p-4 rounded-lg bg-rose-50 text-rose-700 text-sm">Failed to load metrics: {error}</div>
  }
  if (!metrics) {
    return <div className="text-sm text-slate-500">Loading dashboard metrics...</div>
  }

  const riskChartData = Object.entries(metrics.risk_distribution).map(([name, value]) => ({
    name,
    value,
  }))

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Safety & Compliance Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time autonomous voice agent auditing metrics from backend APIs
          </p>
        </div>
        <Link
          to="/alerts"
          className="px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
        >
          Active Alerts ({metrics.active_alerts_count})
        </Link>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <MetricCard title="Total Calls Processed" value={metrics.total_calls} accent="indigo" />
        <MetricCard title="Total Violations" value={metrics.total_violations} accent="amber" />
        <MetricCard title="Critical Violations" value={metrics.critical_violations} accent="rose" />
        <MetricCard
          title="Compliance Rate"
          value={`${metrics.compliance_percentage}%`}
          accent="emerald"
        />
        <MetricCard
          title="Avg Audit Latency"
          value={`${metrics.avg_latency_ms.toFixed(2)} ms`}
          subtitle={`P95: ${metrics.p95_latency_ms.toFixed(2)} ms`}
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold mb-4">Violation Trends</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={metrics.violation_trends}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="calls" name="Total Calls" fill="#6366f1" radius={[4, 4, 0, 0]} />
                <Bar dataKey="violations" name="Violations" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                <Bar dataKey="critical" name="Critical" fill="#e11d48" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold mb-4">Risk Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={riskChartData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={50}
                  outerRadius={80}
                  paddingAngle={3}
                >
                  {riskChartData.map((entry) => (
                    <Cell key={entry.name} fill={RISK_COLORS[entry.name] || '#64748b'} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="flex flex-wrap justify-center gap-3 text-xs mt-2">
            {riskChartData.map((d) => (
              <span key={d.name} className="flex items-center gap-1.5">
                <span
                  className="w-2.5 h-2.5 rounded-full"
                  style={{ backgroundColor: RISK_COLORS[d.name] }}
                />
                {d.name}: {d.value}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Recent High-Risk Calls */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h2 className="text-sm font-semibold">Recent High-Risk Calls</h2>
          <Link to="/calls" className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline">
            View all calls
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Call ID</th>
                <th className="px-5 py-3">Agent</th>
                <th className="px-5 py-3">Risk</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Audited At</th>
                <th className="px-5 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {metrics.recent_high_risk_calls.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-5 py-6 text-center text-slate-500">
                    No high-risk calls recorded yet.
                  </td>
                </tr>
              ) : (
                metrics.recent_high_risk_calls.map((c) => (
                  <tr key={c.audit_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-5 py-3 font-mono text-xs font-medium">{c.call_id}</td>
                    <td className="px-5 py-3">{c.agent_id}</td>
                    <td className="px-5 py-3">
                      <RiskBadge level={c.risk_level} score={c.risk_score} />
                    </td>
                    <td className="px-5 py-3">
                      <StatusBadge status={c.overall_status} />
                    </td>
                    <td className="px-5 py-3 text-xs text-slate-500">
                      {new Date(c.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <Link
                        to={`/audits/${c.audit_id}`}
                        className="text-indigo-600 dark:text-indigo-400 hover:underline text-xs font-medium"
                      >
                        Inspect Audit
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
