import type {
  AgentAnalysisResult,
  ApiLog,
  ApprovalRequest,
  Integration,
  MonitoringMetrics,
  User,
  WebhookEvent,
  Workflow,
  WorkflowExecution,
} from '../types';

const TOKEN_KEY = 'opsmesh_token';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(path, { ...options, headers });
  if (res.status === 204) {
    return undefined as T;
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed with status ${res.status}`);
  }
  return data as T;
}

export const api = {
  health: () => apiFetch<{ status: string; llm_provider: string; database: string }>('/api/health'),

  login: (email: string, password: string) =>
    apiFetch<{ access_token: string; user: User }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  me: () => apiFetch<User>('/api/auth/me'),

  getIntegrations: () => apiFetch<Integration[]>('/api/integrations'),
  createIntegration: (payload: Record<string, unknown>) =>
    apiFetch<Integration>('/api/integrations', { method: 'POST', body: JSON.stringify(payload) }),
  updateIntegration: (id: string, payload: Record<string, unknown>) =>
    apiFetch<Integration>(`/api/integrations/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  testIntegration: (id: string) =>
    apiFetch<{ success: boolean; latency_ms: number; status: string; message: string; connector_mode: string }>(
      `/api/integrations/${id}/test`,
      { method: 'POST' },
    ),
  deleteIntegration: (id: string) =>
    apiFetch<void>(`/api/integrations/${id}`, { method: 'DELETE' }),

  getWorkflows: () => apiFetch<Workflow[]>('/api/workflows'),
  createWorkflow: (payload: Record<string, unknown>) =>
    apiFetch<Workflow>('/api/workflows', { method: 'POST', body: JSON.stringify(payload) }),
  updateWorkflow: (id: string, payload: Record<string, unknown>) =>
    apiFetch<Workflow>(`/api/workflows/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  executeWorkflow: (id: string, payload: Record<string, unknown>, trigger_source = 'manual') =>
    apiFetch<WorkflowExecution>(`/api/workflows/${id}/execute`, {
      method: 'POST',
      body: JSON.stringify({ payload, trigger_source }),
    }),

  getExecutions: (status?: string, search?: string) => {
    const params = new URLSearchParams();
    if (status) params.set('status', status);
    if (search) params.set('search', search);
    const qs = params.toString();
    return apiFetch<WorkflowExecution[]>(`/api/executions${qs ? `?${qs}` : ''}`);
  },
  retryExecution: (id: string) =>
    apiFetch<WorkflowExecution>(`/api/executions/${id}/retry`, { method: 'POST' }),

  getWebhookEvents: () => apiFetch<WebhookEvent[]>('/api/webhooks/events'),
  sendTestWebhook: (slug: string, payload: Record<string, unknown>, idempotencyKey?: string) =>
    apiFetch<WebhookEvent>(`/api/webhooks/${slug}`, {
      method: 'POST',
      headers: idempotencyKey ? { 'X-Idempotency-Key': idempotencyKey } : undefined,
      body: JSON.stringify(payload),
    }),

  analyzeRequest: (request_text: string, source = 'ai_console', metadata: Record<string, unknown> = {}) =>
    apiFetch<AgentAnalysisResult>('/api/agent/analyze', {
      method: 'POST',
      body: JSON.stringify({ request_text, source, metadata }),
    }),

  getApprovals: (status?: string) =>
    apiFetch<ApprovalRequest[]>(`/api/approvals${status ? `?status=${status}` : ''}`),
  approveRequest: (id: string, note?: string) =>
    apiFetch<ApprovalRequest>(`/api/approvals/${id}/approve`, {
      method: 'POST',
      body: JSON.stringify({ note }),
    }),
  rejectRequest: (id: string, note?: string) =>
    apiFetch<ApprovalRequest>(`/api/approvals/${id}/reject`, {
      method: 'POST',
      body: JSON.stringify({ note }),
    }),

  getMetrics: () => apiFetch<MonitoringMetrics>('/api/monitoring/metrics'),
  getLogs: (statusCodeMin?: number, pathContains?: string) => {
    const params = new URLSearchParams();
    if (statusCodeMin) params.set('status_code_min', String(statusCodeMin));
    if (pathContains) params.set('path_contains', pathContains);
    const qs = params.toString();
    return apiFetch<ApiLog[]>(`/api/monitoring/logs${qs ? `?${qs}` : ''}`);
  },
};
