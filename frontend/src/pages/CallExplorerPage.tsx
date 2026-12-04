import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Download, Search } from 'lucide-react'
import { RiskBadge } from '../components/RiskBadge'
import { StatusBadge } from '../components/StatusBadge'
import { api } from '../services/api'
import type { CallRecord } from '../types'

export const CallExplorerPage: React.FC = () => {
  const [calls, setCalls] = useState<CallRecord[]>([])
  const [total, setTotal] = useState(0)
  const [search, setSearch] = useState('')
  const [agentId, setAgentId] = useState('')
  const [riskLevel, setRiskLevel] = useState('')
  const [status, setStatus] = useState('')
  const [startDate, setStartDate] = useState('')
  const [loading, setLoading] = useState(true)

  const loadCalls = () => {
    setLoading(true)
    api
      .listCalls({
        search: search || undefined,
        agent_id: agentId || undefined,
        risk_level: riskLevel || undefined,
        status: status || undefined,
        start_date: startDate ? new Date(startDate).toISOString() : undefined,
      })
      .then((res) => {
        setCalls(res.items)
        setTotal(res.total)
      })
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    loadCalls()
  }, [riskLevel, status, startDate])

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Call Explorer</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Search, filter, and inspect audited voice-agent conversations ({total} total)
          </p>
        </div>
        <div className="flex gap-2">
          <a
            href="/api/v1/audits/export?format=csv"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </a>
          <a
            href="/api/v1/audits/export?format=json"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            <Download className="w-3.5 h-3.5" /> Export JSON
          </a>
        </div>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
        <div className="relative md:col-span-2">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && loadCalls()}
            placeholder="Search by Call ID or Agent ID..."
            className="w-full pl-9 pr-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          />
        </div>
        <input
          type="text"
          value={agentId}
          onChange={(e) => setAgentId(e.target.value)}
          onBlur={loadCalls}
          placeholder="Filter Agent ID"
          className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
        />
        <select
          value={riskLevel}
          onChange={(e) => setRiskLevel(e.target.value)}
          className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
        >
          <option value="">All Risk Levels</option>
          <option value="Low">Low</option>
          <option value="Medium">Medium</option>
          <option value="High">High</option>
          <option value="Critical">Critical</option>
        </select>
        <div className="flex gap-2">
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            className="flex-1 px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          >
            <option value="">All Statuses</option>
            <option value="compliant">Compliant</option>
            <option value="flagged">Flagged</option>
            <option value="violation">Violation</option>
            <option value="critical_violation">Critical Violation</option>
          </select>
          <button
            onClick={loadCalls}
            className="px-3 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
          >
            Go
          </button>
        </div>
      </div>

      {/* Table */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Call ID</th>
                <th className="px-5 py-3">Agent</th>
                <th className="px-5 py-3">Customer (Anon)</th>
                <th className="px-5 py-3">Duration</th>
                <th className="px-5 py-3">Risk</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Call Time</th>
                <th className="px-5 py-3 text-right">Audit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {loading ? (
                <tr>
                  <td colSpan={8} className="px-5 py-6 text-center text-slate-500">
                    Loading calls...
                  </td>
                </tr>
              ) : calls.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-5 py-6 text-center text-slate-500">
                    No calls match the selected filters.
                  </td>
                </tr>
              ) : (
                calls.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-5 py-3 font-mono text-xs font-medium">{c.call_id}</td>
                    <td className="px-5 py-3">{c.agent_id}</td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-500">{c.customer_anon_id}</td>
                    <td className="px-5 py-3">{c.duration_seconds}s</td>
                    <td className="px-5 py-3">
                      {c.risk_level && <RiskBadge level={c.risk_level} score={c.risk_score} />}
                    </td>
                    <td className="px-5 py-3">
                      {c.overall_status && <StatusBadge status={c.overall_status} />}
                    </td>
                    <td className="px-5 py-3 text-xs text-slate-500">
                      {new Date(c.call_timestamp).toLocaleString()}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {c.audit_id && (
                        <Link
                          to={`/audits/${c.audit_id}`}
                          className="text-indigo-600 dark:text-indigo-400 hover:underline text-xs font-medium"
                        >
                          View Report
                        </Link>
                      )}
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
