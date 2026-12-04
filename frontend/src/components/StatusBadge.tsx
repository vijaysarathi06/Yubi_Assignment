import React from 'react'

const statusStyles: Record<string, string> = {
  compliant: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300',
  flagged: 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300',
  violation: 'bg-orange-100 text-orange-800 dark:bg-orange-950/70 dark:text-orange-300',
  critical_violation: 'bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300',
  pending_review: 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300',
  confirmed_violation: 'bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300',
  false_positive: 'bg-slate-200 text-slate-800 dark:bg-slate-800 dark:text-slate-300',
  resolved: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300',
}

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const cls = statusStyles[status] || 'bg-slate-100 text-slate-700'
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-medium ${cls}`}>
      {status.replace(/_/g, ' ')}
    </span>
  )
}
