"""Pydantic v2 schemas for OpsMesh API request validation and response serialization."""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Auth & Users ---
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    role: Literal["admin", "operator", "viewer"] = "operator"


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Integrations ---
class IntegrationCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    slug: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9_-]+$")
    category: Literal["crm", "inventory", "support", "orders", "email", "rest_api"]
    connector_mode: Literal["mock", "live_http"] = "mock"
    auth_type: Literal["api_key", "oauth2", "bearer", "none"] = "api_key"
    base_url: str = ""
    webhook_secret: Optional[str] = None
    credentials: Dict[str, Any] = Field(default_factory=dict)
    config: Dict[str, Any] = Field(default_factory=dict)


class IntegrationUpdate(BaseModel):
    name: Optional[str] = None
    connector_mode: Optional[Literal["mock", "live_http"]] = None
    auth_type: Optional[Literal["api_key", "oauth2", "bearer", "none"]] = None
    base_url: Optional[str] = None
    webhook_secret: Optional[str] = None
    credentials: Optional[Dict[str, Any]] = None
    config: Optional[Dict[str, Any]] = None
    status: Optional[Literal["connected", "disconnected", "error"]] = None


class IntegrationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    slug: str
    category: str
    connector_mode: str
    auth_type: str
    base_url: str
    has_webhook_secret: bool = False
    masked_credentials: Dict[str, str] = Field(default_factory=dict)
    config: Dict[str, Any]
    status: str
    last_sync_at: Optional[datetime]
    last_error: Optional[str]
    created_at: datetime
    updated_at: datetime


class IntegrationTestResponse(BaseModel):
    integration_id: str
    slug: str
    connector_mode: str
    success: bool
    latency_ms: float
    status: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)


# --- Workflows ---
NodeType = Literal[
    "trigger",
    "ai_classification",
    "database_lookup",
    "api_request",
    "condition",
    "data_transformation",
    "approval",
    "notification",
    "end",
]


class WorkflowNodeSchema(BaseModel):
    node_key: str = Field(..., min_length=1, max_length=80)
    node_type: NodeType
    label: str = Field(..., min_length=1, max_length=120)
    position_x: float = 0.0
    position_y: float = 0.0
    config: Dict[str, Any] = Field(default_factory=dict)


class WorkflowConnectionSchema(BaseModel):
    edge_key: str = Field(..., min_length=1, max_length=100)
    source_node_key: str = Field(..., min_length=1, max_length=80)
    target_node_key: str = Field(..., min_length=1, max_length=80)
    condition_label: Optional[str] = None


class WorkflowCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    description: str = ""
    trigger_type: Literal["manual", "webhook", "api", "ai_agent"] = "manual"
    is_active: bool = True
    timeout_seconds: int = Field(default=120, ge=5, le=3600)
    max_retries: int = Field(default=2, ge=0, le=5)
    nodes: List[WorkflowNodeSchema] = Field(default_factory=list)
    connections: List[WorkflowConnectionSchema] = Field(default_factory=list)


class WorkflowUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = None
    trigger_type: Optional[Literal["manual", "webhook", "api", "ai_agent"]] = None
    is_active: Optional[bool] = None
    timeout_seconds: Optional[int] = Field(default=None, ge=5, le=3600)
    max_retries: Optional[int] = Field(default=None, ge=0, le=5)
    nodes: Optional[List[WorkflowNodeSchema]] = None
    connections: Optional[List[WorkflowConnectionSchema]] = None


class WorkflowNodeResponse(WorkflowNodeSchema):
    model_config = ConfigDict(from_attributes=True)
    id: str


class WorkflowConnectionResponse(WorkflowConnectionSchema):
    model_config = ConfigDict(from_attributes=True)
    id: str


class WorkflowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: str
    trigger_type: str
    is_active: bool
    version: int
    timeout_seconds: int
    max_retries: int
    created_at: datetime
    updated_at: datetime
    nodes: List[WorkflowNodeResponse] = Field(default_factory=list)
    connections: List[WorkflowConnectionResponse] = Field(default_factory=list)


class WorkflowExecuteRequest(BaseModel):
    payload: Dict[str, Any] = Field(default_factory=dict)
    trigger_source: str = "manual"


# --- Executions ---
class ExecutionStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    node_key: str
    node_type: str
    node_label: str
    step_order: int
    status: str
    input_data: Dict[str, Any]
    output_data: Optional[Dict[str, Any]]
    error_message: Optional[str]
    duration_ms: Optional[int]
    started_at: datetime
    completed_at: Optional[datetime]


class ExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    workflow_id: str
    workflow_name: str
    trigger_source: str
    status: str
    input_payload: Dict[str, Any]
    output_payload: Optional[Dict[str, Any]]
    error_message: Optional[str]
    retry_count: int
    duration_ms: Optional[int]
    started_at: datetime
    completed_at: Optional[datetime]
    steps: List[ExecutionStepResponse] = Field(default_factory=list)


# --- Webhooks ---
class WebhookEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    integration_slug: str
    idempotency_key: str
    event_type: str
    signature_valid: Optional[bool]
    payload: Dict[str, Any]
    delivery_status: str
    execution_id: Optional[str]
    error_message: Optional[str]
    received_at: datetime


# --- AI Operations Agent ---
class AgentAnalyzeRequest(BaseModel):
    request_text: str = Field(..., min_length=3, max_length=4000)
    source: str = "customer_portal"
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AgentEntity(BaseModel):
    customer_email: Optional[str] = None
    order_id: Optional[str] = None
    sku: Optional[str] = None
    amount: Optional[float] = None
    urgency: Literal["low", "medium", "high", "critical"] = "medium"


class AgentAnalysisResult(BaseModel):
    intent: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    risk_level: Literal["low", "medium", "high", "critical"]
    requires_human_approval: bool
    entities: AgentEntity
    recommended_workflow_name: str
    recommended_actions: List[str]
    tool_trace: List[Dict[str, Any]] = Field(default_factory=list)
    reasoning: str
    provider_used: str


class AgentRecommendRequest(BaseModel):
    execution_id: Optional[str] = None
    context: Dict[str, Any] = Field(default_factory=dict)
    request_text: Optional[str] = None


# --- Approvals ---
class ApprovalDecisionRequest(BaseModel):
    note: Optional[str] = None


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    execution_id: str
    workflow_id: str
    workflow_name: str
    node_key: str
    action_summary: str
    risk_level: str
    context_data: Dict[str, Any]
    ai_recommendation: Optional[Dict[str, Any]]
    status: str
    decided_by: Optional[str]
    decision_note: Optional[str]
    created_at: datetime
    decided_at: Optional[datetime]


# --- Monitoring ---
class MonitoringMetricsResponse(BaseModel):
    total_executions: int
    successful_executions: int
    failed_executions: int
    waiting_approval_executions: int
    pending_approvals: int
    avg_execution_duration_ms: float
    api_request_volume: int
    api_error_rate_pct: float
    avg_api_latency_ms: float
    connected_integrations: int
    total_integrations: int
    executions_by_status: Dict[str, int]
    executions_timeline: List[Dict[str, Any]]
    workflow_analytics: List[Dict[str, Any]]
    recent_alerts: List[Dict[str, Any]]


class ApiLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    method: str
    path: str
    status_code: int
    latency_ms: float
    user_email: Optional[str]
    error_detail: Optional[str]
    created_at: datetime
