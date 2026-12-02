export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'admin' | 'operator' | 'viewer';
  is_active: boolean;
  created_at: string;
}

export interface Integration {
  id: string;
  name: string;
  slug: string;
  category: 'crm' | 'inventory' | 'support' | 'orders' | 'email' | 'rest_api';
  connector_mode: 'mock' | 'live_http';
  auth_type: 'api_key' | 'oauth2' | 'bearer' | 'none';
  base_url: string;
  has_webhook_secret: boolean;
  masked_credentials: Record<string, string>;
  config: Record<string, unknown>;
  status: 'connected' | 'disconnected' | 'error';
  last_sync_at: string | null;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}

export type WorkflowNodeType =
  | 'trigger'
  | 'ai_classification'
  | 'database_lookup'
  | 'api_request'
  | 'condition'
  | 'data_transformation'
  | 'approval'
  | 'notification'
  | 'end';

export interface WorkflowNodeDTO {
  id?: string;
  node_key: string;
  node_type: WorkflowNodeType;
  label: string;
  position_x: number;
  position_y: number;
  config: Record<string, unknown>;
}

export interface WorkflowConnectionDTO {
  id?: string;
  edge_key: string;
  source_node_key: string;
  target_node_key: string;
  condition_label?: string | null;
}

export interface Workflow {
  id: string;
  name: string;
  description: string;
  trigger_type: 'manual' | 'webhook' | 'api' | 'ai_agent';
  is_active: boolean;
  version: number;
  timeout_seconds: number;
  max_retries: number;
  created_at: string;
  updated_at: string;
  nodes: WorkflowNodeDTO[];
  connections: WorkflowConnectionDTO[];
}

export interface ExecutionStep {
  id: string;
  node_key: string;
  node_type: string;
  node_label: string;
  step_order: number;
  status: string;
  input_data: Record<string, unknown>;
  output_data: Record<string, unknown> | null;
  error_message: string | null;
  duration_ms: number | null;
  started_at: string;
  completed_at: string | null;
}

export interface WorkflowExecution {
  id: string;
  workflow_id: string;
  workflow_name: string;
  trigger_source: string;
  status: string;
  input_payload: Record<string, unknown>;
  output_payload: Record<string, unknown> | null;
  error_message: string | null;
  retry_count: number;
  duration_ms: number | null;
  started_at: string;
  completed_at: string | null;
  steps: ExecutionStep[];
}

export interface WebhookEvent {
  id: string;
  integration_slug: string;
  idempotency_key: string;
  event_type: string;
  signature_valid: boolean | null;
  payload: Record<string, unknown>;
  delivery_status: string;
  execution_id: string | null;
  error_message: string | null;
  received_at: string;
}

export interface ApprovalRequest {
  id: string;
  execution_id: string;
  workflow_id: string;
  workflow_name: string;
  node_key: string;
  action_summary: string;
  risk_level: string;
  context_data: Record<string, unknown>;
  ai_recommendation: Record<string, unknown> | null;
  status: 'pending' | 'approved' | 'rejected';
  decided_by: string | null;
  decision_note: string | null;
  created_at: string;
  decided_at: string | null;
}

export interface AgentAnalysisResult {
  intent: string;
  confidence: number;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
  requires_human_approval: boolean;
  entities: {
    customer_email?: string | null;
    order_id?: string | null;
    sku?: string | null;
    amount?: number | null;
    urgency: string;
  };
  recommended_workflow_name: string;
  recommended_actions: string[];
  tool_trace: Array<Record<string, unknown>>;
  reasoning: string;
  provider_used: string;
}

export interface MonitoringMetrics {
  total_executions: number;
  successful_executions: number;
  failed_executions: number;
  waiting_approval_executions: number;
  pending_approvals: number;
  avg_execution_duration_ms: number;
  api_request_volume: number;
  api_error_rate_pct: number;
  avg_api_latency_ms: number;
  connected_integrations: number;
  total_integrations: number;
  executions_by_status: Record<string, number>;
  executions_timeline: Array<{ time: string; completed: number; failed: number; waiting: number }>;
  workflow_analytics: Array<{ workflow_name: string; total: number; completed: number; failed: number; avg_ms: number }>;
  recent_alerts: Array<{ id: string; severity: string; source: string; title: string; message: string; created_at: string }>;
}

export interface ApiLog {
  id: string;
  method: string;
  path: string;
  status_code: number;
  latency_ms: number;
  user_email: string | null;
  error_detail: string | null;
  created_at: string;
}
