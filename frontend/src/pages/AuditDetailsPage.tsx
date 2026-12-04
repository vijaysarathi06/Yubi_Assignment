import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, CheckCircle2, XCircle } from 'lucide-react'
import { RiskBadge } from '../components/RiskBadge'
import { StatusBadge } from '../components/StatusBadge'
import { api } from '../services/api'
import type { AuditDetail } from '../types'

export const AuditDetailsPage: React.FC = () => {
  const { auditId } = useParams<{ auditId: string }>()
  const [audit, setAudit] = useState<AuditDetail | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!auditId) return
    api.getAuditDetail(auditId).then(setAudit).catch((e) => setError(e.message))
  }, [auditId])

  if (error) return <div className="text-rose-600 text-sm">Error: {error}</div>
  if (!audit) return <div className="text-slate-500 text-sm">Loading audit report...</div>

  // Map turn_index -> violations for transcript highlighting
  const turnViolations = new Map<number, string[]>()
  audit.violations.forEach((v) => {
    v.evidence_spans.forEach((span) => {
      const list = turnViolations.get(span.turn_index) || []
      list.push(`${v.policy_name} (${v.severity})`)
      turnViolations.set(span.turn_index, list)
    })
  })

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link
            to="/calls"
            className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div>
            <h1 className="text-xl font-bold tracking-tight">Audit Report: {audit.call_id}</h1>
            <p className="text-xs text-slate-500">
              Audit ID: {audit.id} • Agent: {audit.agent_id} • Auditor v{audit.auditor_version}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <RiskBadge level={audit.risk_level} score={audit.risk_score} />
          <StatusBadge status={audit.overall_status} />
        </div>
      </div>

      {/* Summary Metadata */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-xs text-slate-500">Processing Duration</div>
          <div className="text-lg font-semibold mt-1">{audit.processing_duration_ms.toFixed(2)} ms</div>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-xs text-slate-500">AI Provider</div>
          <div className="text-lg font-semibold mt-1">
            {audit.ai_provider_used} {audit.ai_fallback_triggered ? '(Fallback)' : ''}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-xs text-slate-500">Violations Detected</div>
          <div className="text-lg font-semibold mt-1">{audit.violations.length}</div>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-xs text-slate-500">Customer (Anonymized)</div>
          <div className="text-sm font-mono font-semibold mt-1">{audit.customer_anon_id || 'anon'}</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Transcript with Highlighted Evidence */}
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
          <h2 className="text-sm font-semibold">Conversation Transcript</h2>
          <div className="space-y-3 max-h-[520px] overflow-y-auto pr-1">
            {audit.transcript.map((turn) => {
              const flaggedBy = turnViolations.get(turn.turn_index)
              const isAgent = turn.speaker === 'agent'
              return (
                <div
                  key={turn.turn_index}
                  className={`p-3.5 rounded-lg border text-sm ${
                    flaggedBy
                      ? 'border-rose-300 bg-rose-50/70 dark:border-rose-800 dark:bg-rose-950/30'
                      : 'border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30'
                  }`}
                >
                  <div className="flex items-center justify-between mb-1">
                    <span
                      className={`text-xs font-semibold uppercase ${
                        isAgent ? 'text-indigo-600 dark:text-indigo-400' : 'text-slate-600 dark:text-slate-400'
                      }`}
                    >
                      #{turn.turn_index} • {turn.speaker}
                    </span>
                    {turn.timestamp_offset_sec !== undefined && (
                      <span className="text-[11px] text-slate-400">{turn.timestamp_offset_sec}s</span>
                    )}
                  </div>
                  <p className="leading-relaxed">{turn.text}</p>
                  {flaggedBy && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {flaggedBy.map((label, i) => (
                        <span
                          key={i}
                          className="text-[11px] px-2 py-0.5 rounded bg-rose-100 text-rose-800 dark:bg-rose-900/60 dark:text-rose-200 font-medium"
                        >
                          {label}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>

        {/* Violations + AI Summary */}
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-sm font-semibold mb-2">AI Contextual Summary</h2>
            <p className="text-sm text-slate-600 dark:text-slate-300">{audit.ai_summary}</p>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
            <h2 className="text-sm font-semibold">Detected Violations ({audit.violations.length})</h2>
            {audit.violations.length === 0 ? (
              <p className="text-sm text-emerald-600">No policy violations detected.</p>
            ) : (
              audit.violations.map((v) => (
                <div
                  key={v.id}
                  className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold">{v.policy_name}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 uppercase">
                        {v.source}
                      </span>
                      <RiskBadge level={v.severity} />
                    </div>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300">{v.explanation}</p>
                  <div className="text-[11px] text-slate-500">
                    Policy: {v.policy_id} (v{v.policy_version}) • Confidence: {(v.confidence * 100).toFixed(0)}%
                  </div>
                  {v.evidence_spans.map((s, idx) => (
                    <div
                      key={idx}
                      className="text-xs font-mono bg-slate-100 dark:bg-slate-800 p-2 rounded border-l-2 border-rose-500"
                    >
                      Turn #{s.turn_index} ({s.speaker}): &ldquo;{s.quote}&rdquo;
                    </div>
                  ))}
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Deterministic Invariant Results & Processing Timeline */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-2.5">
          <h2 className="text-sm font-semibold mb-3">Invariant Verification Results</h2>
          {audit.invariant_results.map((inv) => (
            <div key={inv.id} className="flex items-start gap-2.5 text-sm py-1.5 border-b last:border-0 border-slate-100 dark:border-slate-800">
              {inv.passed ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
              ) : (
                <XCircle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
              )}
              <div>
                <div className="font-medium text-xs">
                  {inv.invariant_id}: {inv.invariant_name}
                </div>
                <div className="text-xs text-slate-500">{inv.details}</div>
              </div>
            </div>
          ))}
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold mb-3">Processing Timeline</h2>
          <div className="space-y-2">
            {audit.processing_timeline.map((step, i) => (
              <div
                key={i}
                className="flex items-center justify-between text-xs p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/50"
              >
                <span className="font-mono font-medium">{String(step.step)}</span>
                <span className="text-slate-500">{String(step.duration_ms)} ms</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
