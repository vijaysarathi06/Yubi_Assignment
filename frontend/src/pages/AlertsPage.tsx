import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { RiskBadge } from '../components/RiskBadge'
import { StatusBadge } from '../components/StatusBadge'
import { api } from '../services/api'
import type { AlertItem } from '../types'

export const AlertsPage: React.FC = () => {
  const [alerts, setAlerts] = useState<AlertItem[]>([])
  const [statusFilter, setStatusFilter] = useState('')
  const [notes, setNotes] = useState<Record<string, string>>({})

  const load = () => {
    api
      .listAlerts({ review_status: statusFilter || undefined })
      .then((res) => setAlerts(res.items))
  }

  useEffect(() => {
    load()
  }, [statusFilter])

  const handleReview = async (alertId: string, newStatus: string) => {
    await api.submitReview({
      alert_id: alertId,
      reviewer_id: 'compliance-officer-1',
      new_status: newStatus,
      notes: notes[alertId] || `Marked as ${newStatus}`,
    })
    load()
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Alerts & Human Review</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Review critical violations and repeated incidents (original audit findings remain immutable)
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
        >
          <option value="">All Review Statuses</option>
          <option value="pending_review">Pending Review</option>
          <option value="confirmed_violation">Confirmed Violation</option>
          <option value="false_positive">False Positive</option>
          <option value="resolved">Resolved</option>
        </select>
      </div>

      <div className="space-y-4">
        {alerts.length === 0 ? (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
            No alerts match the current filter.
          </div>
        ) : (
          alerts.map((a) => (
            <div
              key={a.id}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <RiskBadge level={a.severity} />
                  <span className="font-semibold text-sm">{a.title}</span>
                  <span className="text-xs font-mono text-slate-400">{a.alert_type}</span>
                </div>
                <StatusBadge status={a.review_status} />
              </div>

              <p className="text-sm text-slate-600 dark:text-slate-300">{a.description}</p>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100 dark:border-slate-800">
                <div className="flex items-center gap-2 flex-1 min-w-[240px]">
                  <input
                    type="text"
                    placeholder="Reviewer notes..."
                    value={notes[a.id] || ''}
                    onChange={(e) => setNotes({ ...notes, [a.id]: e.target.value })}
                    className="flex-1 px-3 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                  />
                  {a.audit_id && (
                    <Link
                      to={`/audits/${a.audit_id}`}
                      className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline whitespace-nowrap"
                    >
                      View Audit
                    </Link>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleReview(a.id, 'confirmed_violation')}
                    className="px-3 py-1.5 rounded-lg bg-rose-600 text-white text-xs font-medium hover:bg-rose-700"
                  >
                    Confirm Violation
                  </button>
                  <button
                    onClick={() => handleReview(a.id, 'false_positive')}
                    className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
                  >
                    False Positive
                  </button>
                  <button
                    onClick={() => handleReview(a.id, 'resolved')}
                    className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700"
                  >
                    Resolve
                  </button>
                </div>
              </div>

              {a.reviews.length > 0 && (
                <div className="text-xs text-slate-500 space-y-1 pt-1">
                  {a.reviews.map((r) => (
                    <div key={r.id}>
                      • <strong>{r.reviewer_id}</strong> changed {r.previous_status} → {r.new_status}: &ldquo;{r.notes}&rdquo;
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  )
}
