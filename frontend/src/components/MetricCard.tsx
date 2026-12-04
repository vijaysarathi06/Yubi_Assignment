import React from 'react'

interface MetricCardProps {
  title: string
  value: string | number
  subtitle?: string
  accent?: 'default' | 'emerald' | 'amber' | 'rose' | 'indigo'
}

const accentMap: Record<string, string> = {
  default: 'text-slate-900 dark:text-white',
  emerald: 'text-emerald-600 dark:text-emerald-400',
  amber: 'text-amber-600 dark:text-amber-400',
  rose: 'text-rose-600 dark:text-rose-400',
  indigo: 'text-indigo-600 dark:text-indigo-400',
}

export const MetricCard: React.FC<MetricCardProps> = ({
  title,
  value,
  subtitle,
  accent = 'default',
}) => (
  <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm">
    <div className="text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
      {title}
    </div>
    <div className={`mt-2 text-2xl font-bold tracking-tight ${accentMap[accent]}`}>
      {value}
    </div>
    {subtitle && (
      <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">{subtitle}</div>
    )}
  </div>
)
