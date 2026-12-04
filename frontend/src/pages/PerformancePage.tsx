import React, { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { MetricCard } from '../components/MetricCard'
import { api } from '../services/api'
import type { MetricsData } from '../types'

export const PerformancePage: React.FC = () => {
  const [metrics, setMetrics] = useState<MetricsData | null>(null)

  useEffect(() => {
    api.getMetrics().then(setMetrics)
  }, [])

  if (!metrics) return <div className="text-sm text-slate-500">Loading performance telemetry...</div>

  const latencyBars = [
    { name: 'Average', ms: metrics.avg_latency_ms },
    { name: 'P50', ms: metrics.p50_latency_ms },
    { name: 'P95', ms: metrics.p95_latency_ms },
    { name: 'P99', ms: metrics.p99_latency_ms },
  ]

  const categoryBars = Object.entries(metrics.violation_by_category).map(([category, count]) => ({
    category: category.replace(/_/g, ' '),
    count,
  }))

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Performance & Reliability Monitoring</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Live pipeline latency percentiles, throughput, AI fallback rate, and violation breakdown
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <MetricCard title="Throughput" value={`${metrics.throughput_cps} calls/s`} accent="indigo" />
        <MetricCard title="P50 Latency" value={`${metrics.p50_latency_ms.toFixed(2)} ms`} />
        <MetricCard title="P95 Latency" value={`${metrics.p95_latency_ms.toFixed(2)} ms`} accent="amber" />
        <MetricCard title="P99 Latency" value={`${metrics.p99_latency_ms.toFixed(2)} ms`} accent="rose" />
        <MetricCard
          title="AI Fallback Rate"
          value={`${metrics.ai_fallback_rate}%`}
          subtitle={`Failures: ${metrics.processing_failures}`}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold mb-4">Audit Processing Latency (ms)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={latencyBars}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="ms" name="Latency (ms)" fill="#6366f1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold mb-4">Violations by Category</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={categoryBars} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis dataKey="category" type="category" width={160} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Violations" fill="#f59e0b" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  )
}
