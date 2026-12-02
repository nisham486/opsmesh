"""Database seeder for initial users, integrations, and starter workflows."""
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import encrypt_credentials, hash_password
from app.models.models import Integration, User, Workflow, WorkflowConnection, WorkflowNode


async def seed_initial_data(db: AsyncSession) -> None:
    """Seed default users, mock integrations, and starter workflows if database is empty."""
    existing_user = (await db.execute(select(User))).scalars().first()
    if existing_user:
        return

    admin = User(
        email="admin@opsmesh.io",
        full_name="Alex Mercer (Admin)",
        hashed_password=hash_password("admin123"),
        role="admin",
    )
    operator = User(
        email="operator@opsmesh.io",
        full_name="Elena Rostova (Operator)",
        hashed_password=hash_password("operator123"),
        role="operator",
    )
    db.add_all([admin, operator])
    await db.flush()

    now = datetime.now(timezone.utc)
    integrations = [
        Integration(
            name="Salesforce CRM (Mock)",
            slug="crm-salesforce",
            category="crm",
            connector_mode="mock",
            auth_type="oauth2",
            base_url="https://mock.crm.opsmesh.local/v1",
            webhook_secret="whsec_crm_mock_secret",
            encrypted_credentials=encrypt_credentials({"client_id": "mock_sf_client", "access_token": "mock_sf_token_9912"}),
            config={"api_version": "v59.0", "simulated": True},
            status="connected",
            last_sync_at=now,
        ),
        Integration(
            name="NetSuite Inventory (Mock)",
            slug="inventory-netsuite",
            category="inventory",
            connector_mode="mock",
            auth_type="api_key",
            base_url="https://mock.inventory.opsmesh.local/v1",
            webhook_secret="whsec_inv_mock_secret",
            encrypted_credentials=encrypt_credentials({"api_key": "mock_ns_key_4481"}),
            config={"warehouse_region": "US-EAST-1", "simulated": True},
            status="connected",
            last_sync_at=now,
        ),
        Integration(
            name="Zendesk Support (Mock)",
            slug="support-zendesk",
            category="support",
            connector_mode="mock",
            auth_type="bearer",
            base_url="https://mock.support.opsmesh.local/v2",
            webhook_secret="whsec_zd_mock_secret",
            encrypted_credentials=encrypt_credentials({"access_token": "mock_zd_token_7731"}),
            config={"default_group": "Enterprise Tier 2", "simulated": True},
            status="connected",
            last_sync_at=now,
        ),
        Integration(
            name="Stripe & Order Hub (Mock)",
            slug="orders-hub",
            category="orders",
            connector_mode="mock",
            auth_type="api_key",
            base_url="https://mock.orders.opsmesh.local/v1",
            webhook_secret="whsec_ord_mock_secret",
            encrypted_credentials=encrypt_credentials({"api_key": "sk_mock_orders_5182"}),
            config={"currency": "USD", "simulated": True},
            status="connected",
            last_sync_at=now,
        ),
        Integration(
            name="SendGrid Email Relay (Mock)",
            slug="email-sendgrid",
            category="email",
            connector_mode="mock",
            auth_type="api_key",
            base_url="https://mock.email.opsmesh.local/v3",
            encrypted_credentials=encrypt_credentials({"api_key": "SG.mock_email_key_8810"}),
            config={"from_address": "ops-noreply@opsmesh.io", "simulated": True},
            status="connected",
            last_sync_at=now,
        ),
        Integration(
            name="External HTTPBin REST API",
            slug="external-rest-api",
            category="rest_api",
            connector_mode="live_http",
            auth_type="none",
            base_url="https://httpbin.org",
            config={"health_path": "/get", "description": "Live public HTTP endpoint for real REST testing"},
            status="connected",
            last_sync_at=now,
        ),
    ]
    db.add_all(integrations)

    # Starter Workflow 1: Enterprise Customer Refund & Order Resolution
    wf1 = Workflow(
        name="Enterprise Customer Refund & Order Resolution",
        description="End-to-end automated customer request triage: AI classification, CRM & order verification, high-value approval gate, refund execution, and email notification.",
        trigger_type="webhook",
        is_active=True,
        timeout_seconds=120,
        max_retries=2,
        created_by=admin.id,
    )
    db.add(wf1)
    await db.flush()

    wf1_nodes = [
        WorkflowNode(workflow_id=wf1.id, node_key="n1", node_type="trigger", label="Customer Request", position_x=40, position_y=180, config={"source": "webhook"}),
        WorkflowNode(workflow_id=wf1.id, node_key="n2", node_type="ai_classification", label="AI Classification", position_x=280, position_y=180, config={"model": "configured"}),
        WorkflowNode(workflow_id=wf1.id, node_key="n3", node_type="database_lookup", label="CRM Lookup", position_x=520, position_y=180, config={"integration_category": "crm", "action": "lookup_customer"}),
        WorkflowNode(workflow_id=wf1.id, node_key="n4", node_type="database_lookup", label="Order Verification", position_x=760, position_y=180, config={"integration_category": "orders", "action": "verify_order"}),
        WorkflowNode(workflow_id=wf1.id, node_key="n5", node_type="condition", label="Amount >= $100?", position_x=1000, position_y=180, config={"field": "amount", "operator": ">=", "value": 100}),
        WorkflowNode(workflow_id=wf1.id, node_key="n6", node_type="approval", label="Human Approval", position_x=1250, position_y=80, config={"risk_level": "high", "action_summary": "Approve refund execution for high-value order"}),
        WorkflowNode(workflow_id=wf1.id, node_key="n7", node_type="api_request", label="Execute Refund", position_x=1500, position_y=180, config={"integration_category": "orders", "action": "process_refund"}),
        WorkflowNode(workflow_id=wf1.id, node_key="n8", node_type="notification", label="Customer Notification", position_x=1740, position_y=180, config={"integration_category": "email", "subject": "Your OpsMesh Request Update"}),
        WorkflowNode(workflow_id=wf1.id, node_key="n9", node_type="end", label="Execution Complete", position_x=1980, position_y=180, config={}),
    ]
    db.add_all(wf1_nodes)

    wf1_edges = [
        WorkflowConnection(workflow_id=wf1.id, edge_key="e1-2", source_node_key="n1", target_node_key="n2"),
        WorkflowConnection(workflow_id=wf1.id, edge_key="e2-3", source_node_key="n2", target_node_key="n3"),
        WorkflowConnection(workflow_id=wf1.id, edge_key="e3-4", source_node_key="n3", target_node_key="n4"),
        WorkflowConnection(workflow_id=wf1.id, edge_key="e4-5", source_node_key="n4", target_node_key="n5"),
        WorkflowConnection(workflow_id=wf1.id, edge_key="e5-6", source_node_key="n5", target_node_key="n6", condition_label="true"),
        WorkflowConnection(workflow_id=wf1.id, edge_key="e5-7", source_node_key="n5", target_node_key="n7", condition_label="false"),
        WorkflowConnection(workflow_id=wf1.id, edge_key="e6-7", source_node_key="n6", target_node_key="n7"),
        WorkflowConnection(workflow_id=wf1.id, edge_key="e7-8", source_node_key="n7", target_node_key="n8"),
        WorkflowConnection(workflow_id=wf1.id, edge_key="e8-9", source_node_key="n8", target_node_key="n9"),
    ]
    db.add_all(wf1_edges)

    # Starter Workflow 2: Automated Inventory Replenishment Pipeline
    wf2 = Workflow(
        name="Automated Inventory Replenishment Pipeline",
        description="Monitors low-stock webhook events, checks warehouse inventory, transforms PO payload, requires manager approval, and notifies operations.",
        trigger_type="webhook",
        is_active=True,
        timeout_seconds=90,
        max_retries=2,
        created_by=admin.id,
    )
    db.add(wf2)
    await db.flush()

    db.add_all([
        WorkflowNode(workflow_id=wf2.id, node_key="t1", node_type="trigger", label="Low Stock Alert", position_x=60, position_y=160, config={}),
        WorkflowNode(workflow_id=wf2.id, node_key="t2", node_type="database_lookup", label="Check Warehouse SKU", position_x=320, position_y=160, config={"integration_category": "inventory", "action": "check_stock"}),
        WorkflowNode(workflow_id=wf2.id, node_key="t3", node_type="data_transformation", label="Build PO Payload", position_x=580, position_y=160, config={"mapping": {"po_sku": "sku"}}),
        WorkflowNode(workflow_id=wf2.id, node_key="t4", node_type="approval", label="Approve Purchase Order", position_x=840, position_y=160, config={"risk_level": "medium", "action_summary": "Approve supplier purchase order"}),
        WorkflowNode(workflow_id=wf2.id, node_key="t5", node_type="notification", label="Notify Supply Chain", position_x=1100, position_y=160, config={"integration_category": "email", "subject": "Inventory PO Dispatched"}),
        WorkflowNode(workflow_id=wf2.id, node_key="t6", node_type="end", label="Done", position_x=1340, position_y=160, config={}),
    ])
    db.add_all([
        WorkflowConnection(workflow_id=wf2.id, edge_key="te1", source_node_key="t1", target_node_key="t2"),
        WorkflowConnection(workflow_id=wf2.id, edge_key="te2", source_node_key="t2", target_node_key="t3"),
        WorkflowConnection(workflow_id=wf2.id, edge_key="te3", source_node_key="t3", target_node_key="t4"),
        WorkflowConnection(workflow_id=wf2.id, edge_key="te4", source_node_key="t4", target_node_key="t5"),
        WorkflowConnection(workflow_id=wf2.id, edge_key="te5", source_node_key="t5", target_node_key="t6"),
    ])

    await db.commit()
