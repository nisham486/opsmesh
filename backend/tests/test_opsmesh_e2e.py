"""Comprehensive API, Orchestration, Webhook, Approval, and AI Agent tests."""
import hashlib
import hmac
import json
import pytest


async def _login(client, email: str = "admin@opsmesh.io", password: str = "admin123") -> dict:
    resp = await client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_health_and_auth_rbac(client):
    health = await client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    # Unauthenticated request rejected
    unauth = await client.get("/api/integrations")
    assert unauth.status_code == 401

    # Viewer role cannot create integration
    reg = await client.post(
        "/api/auth/register",
        json={"email": "viewer@opsmesh.io", "full_name": "Viewer User", "password": "password123", "role": "viewer"},
    )
    assert reg.status_code == 201
    viewer_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    forbidden = await client.post(
        "/api/integrations",
        headers=viewer_headers,
        json={"name": "Test", "slug": "test-viewer", "category": "rest_api", "connector_mode": "mock"},
    )
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_integrations_secret_masking_and_connection_test(client):
    headers = await _login(client)
    create_resp = await client.post(
        "/api/integrations",
        headers=headers,
        json={
            "name": "Custom Billing Mock",
            "slug": "billing-mock",
            "category": "orders",
            "connector_mode": "mock",
            "auth_type": "api_key",
            "base_url": "https://mock.billing.local",
            "credentials": {"api_key": "sk_live_supersecret_9876"},
        },
    )
    assert create_resp.status_code == 201
    data = create_resp.json()
    # Secret must never be exposed in plaintext
    assert "sk_live_supersecret_9876" not in json.dumps(data)
    assert data["masked_credentials"]["api_key"].endswith("9876")

    test_resp = await client.post(f"/api/integrations/{data['id']}/test", headers=headers)
    assert test_resp.status_code == 200
    assert test_resp.json()["success"] is True


@pytest.mark.asyncio
async def test_workflow_approval_pause_and_resume_end_to_end(client):
    headers = await _login(client)
    wf_list = await client.get("/api/workflows", headers=headers)
    assert wf_list.status_code == 200
    wf = next(w for w in wf_list.json() if "Refund" in w["name"])

    # High-value refund ($1450 >= $100) should pause at Human Approval node
    exec_resp = await client.post(
        f"/api/workflows/{wf['id']}/execute",
        headers=headers,
        json={
            "trigger_source": "pytest",
            "payload": {
                "customer_email": "sarah.chen@acmecorp.io",
                "order_id": "ORD-90210",
                "amount": 1450,
                "request_text": "Refund damaged order ORD-90210 ($1450) for sarah.chen@acmecorp.io",
            },
        },
    )
    assert exec_resp.status_code == 201
    ex_data = exec_resp.json()
    assert ex_data["status"] == "waiting_approval"

    # Approval request must exist in Approval Center
    approvals = (await client.get("/api/approvals?status=pending", headers=headers)).json()
    matching = [a for a in approvals if a["execution_id"] == ex_data["id"]]
    assert len(matching) == 1
    approval_id = matching[0]["id"]

    # Approve and verify execution resumes to completed
    approve_resp = await client.post(
        f"/api/approvals/{approval_id}/approve",
        headers=headers,
        json={"note": "Verified damaged unit photo"},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"

    final_exec = (await client.get(f"/api/executions/{ex_data['id']}", headers=headers)).json()
    assert final_exec["status"] == "completed"
    assert len(final_exec["steps"]) >= 7


@pytest.mark.asyncio
async def test_workflow_failure_and_retry_recovery(client):
    headers = await _login(client)
    wf_resp = await client.post(
        "/api/workflows",
        headers=headers,
        json={
            "name": "Failure & Retry Test Flow",
            "description": "Tests failure capture and retry recovery",
            "trigger_type": "manual",
            "max_retries": 0,
            "nodes": [
                {"node_key": "s1", "node_type": "trigger", "label": "Start", "position_x": 0, "position_y": 0, "config": {}},
                {"node_key": "s2", "node_type": "api_request", "label": "Flaky API", "position_x": 200, "position_y": 0, "config": {"integration_category": "orders"}},
                {"node_key": "s3", "node_type": "end", "label": "End", "position_x": 400, "position_y": 0, "config": {}},
            ],
            "connections": [
                {"edge_key": "e1", "source_node_key": "s1", "target_node_key": "s2"},
                {"edge_key": "e2", "source_node_key": "s2", "target_node_key": "s3"},
            ],
        },
    )
    assert wf_resp.status_code == 201
    wf_id = wf_resp.json()["id"]

    fail_exec = (
        await client.post(
            f"/api/workflows/{wf_id}/execute",
            headers=headers,
            json={"payload": {"simulate_failure": True}},
        )
    ).json()
    assert fail_exec["status"] == "failed"
    assert "Simulated downstream error" in fail_exec["error_message"]

    # Retry should recover and complete
    retry_resp = await client.post(f"/api/executions/{fail_exec['id']}/retry", headers=headers)
    assert retry_resp.status_code == 200
    assert retry_resp.json()["status"] == "completed"
    assert retry_resp.json()["retry_count"] == 1


@pytest.mark.asyncio
async def test_webhook_signature_and_idempotency(client):
    headers = await _login(client)
    body_dict = {"event_type": "order.created", "order_id": "ORD-90315", "amount": 50}
    raw_body = json.dumps(body_dict).encode("utf-8")
    secret = "whsec_ord_mock_secret"
    sig = "sha256=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

    # Invalid signature rejected
    bad = await client.post(
        "/api/webhooks/orders-hub",
        content=raw_body,
        headers={"Content-Type": "application/json", "X-Idempotency-Key": "idem-bad-1", "X-OpsMesh-Signature": "sha256=deadbeef"},
    )
    assert bad.status_code == 401

    # Valid signature accepted
    ok1 = await client.post(
        "/api/webhooks/orders-hub",
        content=raw_body,
        headers={"Content-Type": "application/json", "X-Idempotency-Key": "idem-good-1", "X-OpsMesh-Signature": sig},
    )
    assert ok1.status_code == 202
    assert ok1.json()["delivery_status"] == "processed"

    # Duplicate idempotency key suppressed
    ok2 = await client.post(
        "/api/webhooks/orders-hub",
        content=raw_body,
        headers={"Content-Type": "application/json", "X-Idempotency-Key": "idem-good-1", "X-OpsMesh-Signature": sig},
    )
    assert ok2.status_code == 202
    assert ok2.json()["delivery_status"] == "duplicate"

    # Monitoring metrics reflect real executions
    metrics = (await client.get("/api/monitoring/metrics", headers=headers)).json()
    assert metrics["total_executions"] >= 2


@pytest.mark.asyncio
async def test_ai_operations_agent(client):
    headers = await _login(client)
    resp = await client.post(
        "/api/agent/analyze",
        headers=headers,
        json={"request_text": "Customer sarah.chen@acmecorp.io wants a $1450 refund on ORD-90210"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == "refund_request"
    assert data["requires_human_approval"] is True
    assert data["entities"]["order_id"] == "ORD-90210"
    assert len(data["tool_trace"]) == 3
