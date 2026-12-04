import React, { useEffect, useState } from 'react'
import { Plus } from 'lucide-react'
import { RiskBadge } from '../components/RiskBadge'
import { api } from '../services/api'
import type { Policy } from '../types'

export const PolicyManagementPage: React.FC = () => {
  const [policies, setPolicies] = useState<Policy[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [selectedVersions, setSelectedVersions] = useState<Policy | null>(null)
  const [form, setForm] = useState({
    id: '',
    name: '',
    description: '',
    category: 'misleading_claims',
    severity: 'high' as Policy['severity'],
    detection_method: 'hybrid' as Policy['detection_method'],
    pattern: '',
  })

  const load = () => api.listPolicies().then(setPolicies)

  useEffect(() => {
    load()
  }, [])

  const toggleEnabled = async (p: Policy) => {
    await api.updatePolicy(p.id, { is_enabled: !p.is_enabled })
    load()
  }

  const changeSeverity = async (p: Policy, severity: Policy['severity']) => {
    await api.updatePolicy(p.id, { severity })
    load()
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    await api.createPolicy({
      id: form.id,
      name: form.name,
      description: form.description,
      category: form.category,
      severity: form.severity,
      detection_method: form.detection_method,
      is_enabled: true,
      is_critical_invariant: form.severity === 'critical',
      threshold: 0.6,
      rules_config: form.pattern
        ? { rule_type: 'pattern', speaker_scope: 'agent', patterns: [form.pattern] }
        : {},
    })
    setShowCreate(false)
    setForm({
      id: '',
      name: '',
      description: '',
      category: 'misleading_claims',
      severity: 'high',
      detection_method: 'hybrid',
      pattern: '',
    })
    load()
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Policy Management</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Configure example safety policies, severity thresholds, and inspect version history
          </p>
        </div>
        <button
          onClick={() => setShowCreate((s) => !s)}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
        >
          <Plus className="w-4 h-4" /> New Policy
        </button>
      </div>

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4"
        >
          <h2 className="text-sm font-semibold">Create Configurable Policy</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <input
              required
              placeholder="Policy ID (e.g. POL-CUSTOM-01)"
              value={form.id}
              onChange={(e) => setForm({ ...form, id: e.target.value })}
              className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
            <input
              required
              placeholder="Policy Name"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
            <select
              value={form.severity}
              onChange={(e) => setForm({ ...form, severity: e.target.value as Policy['severity'] })}
              className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </select>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <input
              required
              placeholder="Description"
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
            <input
              placeholder="Optional Regex Pattern (e.g. \bfree\s+forever\b)"
              value={form.pattern}
              onChange={(e) => setForm({ ...form, pattern: e.target.value })}
              className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="px-3 py-1.5 text-sm rounded-lg border border-slate-200 dark:border-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-1.5 text-sm rounded-lg bg-indigo-600 text-white font-medium"
            >
              Save Policy
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 gap-4">
        {policies.map((p) => (
          <div
            key={p.id}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 flex flex-wrap items-center justify-between gap-4"
          >
            <div className="space-y-1 max-w-2xl">
              <div className="flex items-center gap-2.5">
                <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
                  {p.id}
                </span>
                <span className="font-semibold text-sm">{p.name}</span>
                <span className="text-xs text-slate-400">v{p.current_version}</span>
                {p.is_critical_invariant && (
                  <span className="text-[11px] px-2 py-0.5 rounded bg-indigo-100 text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300 font-medium">
                    Critical Invariant
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">{p.description}</p>
              <div className="text-[11px] text-slate-400">
                Category: {p.category} • Method: {p.detection_method} • Threshold: {p.threshold}
              </div>
            </div>

            <div className="flex items-center gap-3">
              <RiskBadge level={p.severity} />
              <select
                value={p.severity}
                onChange={(e) => changeSeverity(p, e.target.value as Policy['severity'])}
                className="px-2 py-1 text-xs rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
              >
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
                <option value="critical">critical</option>
              </select>
              <button
                onClick={() => toggleEnabled(p)}
                className={`px-3 py-1 rounded-lg text-xs font-medium ${
                  p.is_enabled
                    ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                    : 'bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
                }`}
              >
                {p.is_enabled ? 'Enabled' : 'Disabled'}
              </button>
              <button
                onClick={() => setSelectedVersions(p)}
                className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline"
              >
                Versions ({p.versions.length})
              </button>
            </div>
          </div>
        ))}
      </div>

      {selectedVersions && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Version History: {selectedVersions.id}</h3>
            <button
              onClick={() => setSelectedVersions(null)}
              className="text-xs text-slate-500 hover:underline"
            >
              Close
            </button>
          </div>
          <div className="space-y-2">
            {selectedVersions.versions.map((v) => (
              <div
                key={v.id}
                className="text-xs p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 flex items-center justify-between"
              >
                <span>
                  <strong>v{v.version}</strong> — Severity: {v.severity}, Enabled:{' '}
                  {v.is_enabled ? 'Yes' : 'No'}
                </span>
                <span className="text-slate-400">{new Date(v.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
