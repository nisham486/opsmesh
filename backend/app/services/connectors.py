"""Integration connectors for OpsMesh: Live HTTP REST connector and realistic local mock connectors."""
import time
from typing import Any, Dict, Optional
import httpx

from app.core.security import decrypt_credentials
from app.models.models import Integration

# Realistic in-memory mock datasets for local enterprise simulation
MOCK_CRM_CUSTOMERS: Dict[str, Dict[str, Any]] = {
    "sarah.chen@acmecorp.io": {
        "customer_id": "CUST-8841",
        "name": "Sarah Chen",
        "company": "Acme Corp",
        "tier": "Enterprise",
        "lifetime_value": 48500.00,
        "account_status": "active",
        "account_manager": "Marcus Vance",
    },
    "david.miller@globex.com": {
        "customer_id": "CUST-4420",
        "name": "David Miller",
        "company": "Globex Industries",
        "tier": "Growth",
        "lifetime_value": 12400.00,
        "account_status": "active",
        "account_manager": "Elena Rostova",
    },
}

MOCK_ORDERS: Dict[str, Dict[str, Any]] = {
    "ORD-90210": {
        "order_id": "ORD-90210",
        "customer_email": "sarah.chen@acmecorp.io",
        "sku": "ENT-SERVER-X4",
        "quantity": 2,
        "amount": 1450.00,
        "currency": "USD",
        "status": "delivered",
        "payment_status": "paid",
        "carrier": "FedEx Priority",
    },
    "ORD-90315": {
        "order_id": "ORD-90315",
        "customer_email": "david.miller@globex.com",
        "sku": "PRO-NODE-12",
        "quantity": 1,
        "amount": 320.00,
        "currency": "USD",
        "status": "processing",
        "payment_status": "paid",
        "carrier": "UPS Ground",
    },
}

MOCK_INVENTORY: Dict[str, Dict[str, Any]] = {
    "ENT-SERVER-X4": {"sku": "ENT-SERVER-X4", "warehouse": "US-EAST-1", "available_qty": 14, "reserved_qty": 3, "reorder_point": 5},
    "PRO-NODE-12": {"sku": "PRO-NODE-12", "warehouse": "US-WEST-2", "available_qty": 42, "reserved_qty": 8, "reorder_point": 10},
}


async def test_integration_connection(integration: Integration) -> Dict[str, Any]:
    """Test either a live HTTP endpoint or a local mock integration contract."""
    start = time.perf_counter()
    creds = decrypt_credentials(integration.encrypted_credentials)

    if integration.connector_mode == "live_http":
        if not integration.base_url:
            return {
                "success": False,
                "latency_ms": round((time.perf_counter() - start) * 1000, 2),
                "status": "error",
                "message": "Base URL is required for live_http connector mode.",
                "details": {"connector_mode": "live_http"},
            }
        headers: Dict[str, str] = {"Accept": "application/json"}
        if integration.auth_type == "api_key" and creds.get("api_key"):
            header_name = integration.config.get("api_key_header", "X-API-Key")
            headers[header_name] = str(creds["api_key"])
        elif integration.auth_type in ("bearer", "oauth2") and creds.get("access_token"):
            headers["Authorization"] = f"Bearer {creds['access_token']}"

        health_path = integration.config.get("health_path", "")
        target_url = f"{integration.base_url.rstrip('/')}/{health_path.lstrip('/')}" if health_path else integration.base_url

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(target_url, headers=headers)
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            ok = 200 <= resp.status_code < 400
            return {
                "success": ok,
                "latency_ms": latency_ms,
                "status": "connected" if ok else "error",
                "message": f"HTTP {resp.status_code} from {target_url}" if ok else f"Endpoint returned HTTP {resp.status_code}",
                "details": {
                    "connector_mode": "live_http",
                    "http_status": resp.status_code,
                    "url": target_url,
                },
            }
        except Exception as exc:
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": False,
                "latency_ms": latency_ms,
                "status": "error",
                "message": f"HTTP connection failed: {str(exc)}",
                "details": {"connector_mode": "live_http", "url": target_url},
            }

    # Local Mock Connector (explicitly labeled as mock)
    latency_ms = round((time.perf_counter() - start) * 1000 + 12.4, 2)
    return {
        "success": True,
        "latency_ms": latency_ms,
        "status": "connected",
        "message": f"Mock {integration.category.upper()} connector '{integration.name}' responded OK (simulated local contract).",
        "details": {
            "connector_mode": "mock",
            "category": integration.category,
            "simulated_contract": True,
        },
    }


async def execute_connector_action(
    category: str,
    action: str,
    payload: Dict[str, Any],
    integration: Optional[Integration] = None,
) -> Dict[str, Any]:
    """Execute an action against either a live HTTP integration or a realistic local mock connector."""
    if integration and integration.status == "disconnected":
        raise RuntimeError(f"Integration '{integration.name}' is disconnected.")

    if integration and integration.connector_mode == "live_http" and integration.base_url:
        creds = decrypt_credentials(integration.encrypted_credentials)
        headers: Dict[str, str] = {"Content-Type": "application/json", "Accept": "application/json"}
        if integration.auth_type == "api_key" and creds.get("api_key"):
            headers[integration.config.get("api_key_header", "X-API-Key")] = str(creds["api_key"])
        elif integration.auth_type in ("bearer", "oauth2") and creds.get("access_token"):
            headers["Authorization"] = f"Bearer {creds['access_token']}"

        method = str(payload.get("method", "POST")).upper()
        path = str(payload.get("path", "")).lstrip("/")
        url = f"{integration.base_url.rstrip('/')}/{path}" if path else integration.base_url
        body = payload.get("body", payload)

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.request(method, url, headers=headers, json=body if method != "GET" else None)
            resp.raise_for_status()
            try:
                data = resp.json()
            except Exception:
                data = {"raw_text": resp.text[:1000]}
        return {
            "connector_mode": "live_http",
            "integration": integration.slug,
            "http_status": resp.status_code,
            "data": data,
        }

    # Local Mock Connectors
    if category == "crm":
        email = str(payload.get("customer_email") or payload.get("email") or "sarah.chen@acmecorp.io").lower()
        customer = MOCK_CRM_CUSTOMERS.get(
            email,
            {
                "customer_id": "CUST-9901",
                "name": email.split("@")[0].replace(".", " ").title(),
                "company": "External Account",
                "tier": "Standard",
                "lifetime_value": 2400.00,
                "account_status": "active",
                "account_manager": "OpsMesh Queue",
            },
        )
        return {"connector_mode": "mock", "system": "CRM", "action": action, "record": customer}

    if category == "orders":
        order_id = str(payload.get("order_id") or "ORD-90210").upper()
        order = MOCK_ORDERS.get(
            order_id,
            {
                "order_id": order_id,
                "customer_email": payload.get("customer_email", "unknown@customer.io"),
                "sku": payload.get("sku", "GEN-ITEM-01"),
                "quantity": 1,
                "amount": float(payload.get("amount", 199.00)),
                "currency": "USD",
                "status": "delivered",
                "payment_status": "paid",
            },
        )
        if action == "process_refund":
            order = {**order, "refund_status": "issued", "refunded_amount": order["amount"]}
        return {"connector_mode": "mock", "system": "Order Management", "action": action, "record": order}

    if category == "inventory":
        sku = str(payload.get("sku") or "ENT-SERVER-X4").upper()
        item = MOCK_INVENTORY.get(
            sku,
            {"sku": sku, "warehouse": "US-EAST-1", "available_qty": 25, "reserved_qty": 2, "reorder_point": 5},
        )
        return {"connector_mode": "mock", "system": "Inventory", "action": action, "record": item}

    if category == "support":
        ticket_id = f"TKT-{abs(hash(str(payload))) % 90000 + 10000}"
        return {
            "connector_mode": "mock",
            "system": "Customer Support",
            "action": action,
            "ticket": {
                "ticket_id": ticket_id,
                "status": "updated" if action == "update_ticket" else "created",
                "priority": payload.get("urgency", "medium"),
                "subject": payload.get("subject", "Automated OpsMesh Case"),
            },
        }

    if category == "email":
        return {
            "connector_mode": "mock",
            "system": "Email Notification",
            "action": "send_email",
            "delivery": {
                "recipient": payload.get("customer_email") or payload.get("recipient") or "ops-alerts@opsmesh.local",
                "subject": payload.get("subject", "OpsMesh Workflow Notification"),
                "status": "queued_in_mock_sink",
            },
        }

    return {
        "connector_mode": "mock",
        "system": "REST API",
        "action": action,
        "echo": payload,
    }
