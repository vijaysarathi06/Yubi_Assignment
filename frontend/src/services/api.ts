import type {
  AlertItem,
  AuditDetail,
  CallRecord,
  HumanReview,
  MetricsData,
  Policy,
} from '../types'

const BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  })
  if (!resp.ok) {
    const body = await resp.text()
    throw new Error(`API ${resp.status}: ${body}`)
  }
  return resp.json() as Promise<T>
}

export const api = {
  getMetrics: () => request<MetricsData>('/api/v1/metrics'),

  listCalls: (params: Record<string, string | undefined>) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v)
    })
    return request<{ total: number; items: CallRecord[] }>(`/api/v1/calls?${qs.toString()}`)
  },

  getAuditDetail: (auditId: string) => request<AuditDetail>(`/api/v1/audits/${auditId}`),

  listPolicies: () => request<Policy[]>('/api/v1/policies'),

  createPolicy: (payload: Partial<Policy>) =>
    request<Policy>('/api/v1/policies', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updatePolicy: (policyId: string, payload: Partial<Policy>) =>
    request<Policy>(`/api/v1/policies/${policyId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  listAlerts: (params: Record<string, string | undefined>) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v)
    })
    return request<{ total: number; items: AlertItem[] }>(`/api/v1/alerts?${qs.toString()}`)
  },

  submitReview: (payload: {
    alert_id: string
    reviewer_id: string
    new_status: string
    notes: string
  }) =>
    request<HumanReview>('/api/v1/reviews', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  ingestCall: (payload: unknown) =>
    request('/api/v1/calls', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
}
