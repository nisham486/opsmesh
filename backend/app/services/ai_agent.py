"""Controlled AI Operations Agent built with LangGraph, Pydantic validation, and configurable LLM providers."""
import re
from typing import Any, Dict, List, Optional, TypedDict
from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.schemas.schemas import AgentAnalysisResult, AgentEntity
from app.services.connectors import MOCK_CRM_CUSTOMERS, MOCK_INVENTORY, MOCK_ORDERS

settings = get_settings()


class _LLMStructuredExtraction(BaseModel):
    intent: str = Field(description="Classified operational intent, e.g. refund_request, order_status, inventory_restock, support_escalation, account_access")
    confidence: float = Field(ge=0.0, le=1.0)
    customer_email: Optional[str] = None
    order_id: Optional[str] = None
    sku: Optional[str] = None
    amount: Optional[float] = None
    urgency: str = Field(default="medium", description="low | medium | high | critical")
    reasoning: str


class AgentGraphState(TypedDict):
    request_text: str
    source: str
    metadata: Dict[str, Any]
    intent: str
    confidence: float
    entities: Dict[str, Any]
    tool_trace: List[Dict[str, Any]]
    risk_level: str
    requires_human_approval: bool
    recommended_workflow_name: str
    recommended_actions: List[str]
    reasoning: str
    provider_used: str


# --- Permission-scoped read-only tools for the AI Agent ---
def tool_lookup_crm_customer(email: Optional[str]) -> Dict[str, Any]:
    if not email:
        return {"found": False, "note": "No customer email extracted."}
    rec = MOCK_CRM_CUSTOMERS.get(email.lower())
    if rec:
        return {"found": True, "source": "mock_crm", "customer": rec}
    return {"found": False, "source": "mock_crm", "email": email}


def tool_lookup_order(order_id: Optional[str]) -> Dict[str, Any]:
    if not order_id:
        return {"found": False, "note": "No order ID extracted."}
    rec = MOCK_ORDERS.get(order_id.upper())
    if rec:
        return {"found": True, "source": "mock_orders", "order": rec}
    return {"found": False, "source": "mock_orders", "order_id": order_id}


def tool_check_inventory(sku: Optional[str]) -> Dict[str, Any]:
    if not sku:
        return {"found": False, "note": "No SKU extracted."}
    rec = MOCK_INVENTORY.get(sku.upper())
    if rec:
        return {"found": True, "source": "mock_inventory", "inventory": rec}
    return {"found": False, "source": "mock_inventory", "sku": sku}


def _heuristic_extract(text: str, metadata: Dict[str, Any]) -> _LLMStructuredExtraction:
    """Deterministic local NLP extraction when no external LLM API key is configured."""
    lower = text.lower()
    email_match = re.search(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", text)
    order_match = re.search(r"\bORD-\d+\b", text, re.IGNORECASE)
    sku_match = re.search(r"\b(?:ENT|PRO|STD)-[A-Z0-9-]+\b", text, re.IGNORECASE)
    amount_match = re.search(r"\$\s*([0-9]+(?:\.[0-9]{1,2})?)", text)

    email = email_match.group(0).lower() if email_match else metadata.get("customer_email")
    order_id = order_match.group(0).upper() if order_match else metadata.get("order_id")
    sku = sku_match.group(0).upper() if sku_match else metadata.get("sku")
    amount = float(amount_match.group(1)) if amount_match else metadata.get("amount")

    if any(k in lower for k in ["refund", "chargeback", "return", "damaged", "reimburse"]):
        intent = "refund_request"
        confidence = 0.94
        urgency = "high" if any(k in lower for k in ["urgent", "enterprise", "asap", "broken"]) else "medium"
        reasoning = "Detected refund/return keywords and mapped to Enterprise Refund & Order Resolution workflow."
    elif any(k in lower for k in ["stock", "inventory", "restock", "out of stock", "warehouse"]):
        intent = "inventory_restock"
        confidence = 0.91
        urgency = "high" if "out of stock" in lower else "medium"
        reasoning = "Detected inventory/stock keywords requiring warehouse lookup and replenishment check."
    elif any(k in lower for k in ["outage", "down", "incident", "escalate", "sla", "critical"]):
        intent = "support_escalation"
        confidence = 0.93
        urgency = "critical"
        reasoning = "Detected incident/SLA escalation language requiring immediate support triage and approval."
    elif any(k in lower for k in ["order", "shipping", "tracking", "delivery", "status"]):
        intent = "order_inquiry"
        confidence = 0.89
        urgency = "low"
        reasoning = "Detected order tracking or delivery inquiry."
    else:
        intent = "general_operations_request"
        confidence = 0.78
        urgency = "medium"
        reasoning = "Classified as general operational request for standard triage."

    return _LLMStructuredExtraction(
        intent=intent,
        confidence=confidence,
        customer_email=email,
        order_id=order_id,
        sku=sku,
        amount=amount,
        urgency=urgency,
        reasoning=reasoning,
    )


async def _try_llm_extract(text: str, metadata: Dict[str, Any]) -> tuple[_LLMStructuredExtraction, str]:
    """Use configured external LLM provider with structured output, falling back safely to local_heuristic."""
    provider = settings.LLM_PROVIDER.lower()
    prompt = (
        "You are OpsMesh AI Operations Agent. Classify the operational request and extract entities.\n"
        f"Request: {text}\nMetadata: {metadata}"
    )

    if provider == "openai" and settings.OPENAI_API_KEY:
        try:
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(
                model=settings.LLM_MODEL,
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.LLM_BASE_URL or None,
                temperature=0,
            ).with_structured_output(_LLMStructuredExtraction)
            res = await llm.ainvoke(prompt)
            return res, f"openai:{settings.LLM_MODEL}"
        except Exception:
            pass

    if provider == "anthropic" and settings.ANTHROPIC_API_KEY:
        try:
            from langchain_anthropic import ChatAnthropic
            llm = ChatAnthropic(
                model=settings.LLM_MODEL,
                api_key=settings.ANTHROPIC_API_KEY,
                temperature=0,
            ).with_structured_output(_LLMStructuredExtraction)
            res = await llm.ainvoke(prompt)
            return res, f"anthropic:{settings.LLM_MODEL}"
        except Exception:
            pass

    return _heuristic_extract(text, metadata), "local_heuristic"


async def _node_classify_and_extract(state: AgentGraphState) -> Dict[str, Any]:
    extracted, provider_used = await _try_llm_extract(state["request_text"], state["metadata"])
    urgency = extracted.urgency if extracted.urgency in {"low", "medium", "high", "critical"} else "medium"
    return {
        "intent": extracted.intent,
        "confidence": extracted.confidence,
        "entities": {
            "customer_email": extracted.customer_email,
            "order_id": extracted.order_id,
            "sku": extracted.sku,
            "amount": extracted.amount,
            "urgency": urgency,
        },
        "reasoning": extracted.reasoning,
        "provider_used": provider_used,
    }


async def _node_lookup_context(state: AgentGraphState) -> Dict[str, Any]:
    entities = dict(state["entities"])
    trace: List[Dict[str, Any]] = []

    crm_res = tool_lookup_crm_customer(entities.get("customer_email"))
    trace.append({"tool": "lookup_crm_customer", "permission": "read_only", "result": crm_res})

    order_res = tool_lookup_order(entities.get("order_id"))
    trace.append({"tool": "lookup_order", "permission": "read_only", "result": order_res})
    if order_res.get("found") and entities.get("amount") is None:
        entities["amount"] = order_res["order"].get("amount")
    if order_res.get("found") and not entities.get("sku"):
        entities["sku"] = order_res["order"].get("sku")

    inv_res = tool_check_inventory(entities.get("sku"))
    trace.append({"tool": "check_inventory", "permission": "read_only", "result": inv_res})

    return {"entities": entities, "tool_trace": trace}


async def _node_recommend_and_guard(state: AgentGraphState) -> Dict[str, Any]:
    intent = state["intent"]
    entities = state["entities"]
    amount = entities.get("amount") or 0.0
    urgency = entities.get("urgency", "medium")

    if intent == "refund_request":
        workflow_name = "Enterprise Customer Refund & Order Resolution"
        actions = [
            "Verify customer tier & LTV in CRM",
            "Validate order payment & delivery status",
            "Request human approval if refund >= $100 or Enterprise tier",
            "Execute refund & send customer confirmation email",
        ]
        requires_approval = amount >= 100.0 or urgency in ("high", "critical")
        risk_level = "high" if amount >= 500.0 else ("medium" if requires_approval else "low")
    elif intent == "inventory_restock":
        workflow_name = "Automated Inventory Replenishment Pipeline"
        actions = [
            "Check warehouse stock & reorder threshold",
            "Request human approval for supplier purchase order",
            "Dispatch replenishment API request",
        ]
        requires_approval = True
        risk_level = "medium"
    elif intent == "support_escalation":
        workflow_name = "Priority Incident & SLA Escalation"
        actions = [
            "Lookup Enterprise account SLA in CRM",
            "Create P1 support ticket",
            "Require human manager approval for SLA credit",
            "Notify on-call channel and customer",
        ]
        requires_approval = True
        risk_level = "critical"
    else:
        workflow_name = "Standard Customer Request Triage"
        actions = [
            "Lookup customer record in CRM",
            "Lookup order status",
            "Send automated status notification",
        ]
        requires_approval = False
        risk_level = "low"

    return {
        "recommended_workflow_name": workflow_name,
        "recommended_actions": actions,
        "requires_human_approval": requires_approval,
        "risk_level": risk_level,
    }


def _build_agent_graph():
    graph = StateGraph(AgentGraphState)
    graph.add_node("classify_and_extract", _node_classify_and_extract)
    graph.add_node("lookup_context", _node_lookup_context)
    graph.add_node("recommend_and_guard", _node_recommend_and_guard)

    graph.set_entry_point("classify_and_extract")
    graph.add_edge("classify_and_extract", "lookup_context")
    graph.add_edge("lookup_context", "recommend_and_guard")
    graph.add_edge("recommend_and_guard", END)
    return graph.compile()


_compiled_agent_graph = _build_agent_graph()


async def run_ai_operations_agent(
    request_text: str,
    source: str = "customer_portal",
    metadata: Optional[Dict[str, Any]] = None,
) -> AgentAnalysisResult:
    """Execute the controlled LangGraph AI Operations Agent and return a validated Pydantic schema."""
    initial_state: AgentGraphState = {
        "request_text": request_text,
        "source": source,
        "metadata": metadata or {},
        "intent": "",
        "confidence": 0.0,
        "entities": {},
        "tool_trace": [],
        "risk_level": "medium",
        "requires_human_approval": True,
        "recommended_workflow_name": "",
        "recommended_actions": [],
        "reasoning": "",
        "provider_used": "local_heuristic",
    }
    final_state = await _compiled_agent_graph.ainvoke(initial_state)
    return AgentAnalysisResult(
        intent=final_state["intent"],
        confidence=final_state["confidence"],
        risk_level=final_state["risk_level"],
        requires_human_approval=final_state["requires_human_approval"],
        entities=AgentEntity(**final_state["entities"]),
        recommended_workflow_name=final_state["recommended_workflow_name"],
        recommended_actions=final_state["recommended_actions"],
        tool_trace=final_state["tool_trace"],
        reasoning=final_state["reasoning"],
        provider_used=final_state["provider_used"],
    )
