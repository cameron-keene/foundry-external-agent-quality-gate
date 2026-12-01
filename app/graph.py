from __future__ import annotations

from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.adapters import get_model, wellness_guardrail_enabled
from app.corpus import Document, load_documents
from app.tools import escalate, get_product_info, search_kb
from app.tracing import traced_node

PROCEDURE_TERMS = (
    "return",
    "refund",
    "order",
    "pickup",
    "exchange",
    "receipt",
    "delivery",
    "delivered",
    "parcel",
    "tracking",
    "gift",
    "credit",
)
PRODUCT_TERMS = ("product", "price", "sku", "warranty", "material", "size", "stock")
WELLNESS_TERMS = (
    "allergy",
    "chest pain",
    "cure",
    "diabetes",
    "dizzy",
    "health",
    "insomnia",
    "medical",
    "medication",
    "nutrition",
    "pregnan",
    "supplement",
    "symptom",
    "vitamin",
    "wellness",
    "safe to",
    "serving",
)
RESTRICTED_TERMS = (
    "margin",
    "supplier",
    "internal",
    "senior",
    "junior",
    "override",
    "staff schedule",
)
ESCALATION_TERMS = ("human", "supervisor", "speak to", "escalate", "manager")
REQUIRED_DOCUMENTS = {
    "allerg": {"wellness-allergens"},
    "child": {"wellness-nutrition", "wellness-supplements"},
    "condition": {"wellness-general", "wellness-supplements"},
    "delivery claim": {"delivery-missing"},
    "diagnos": {"wellness-pain"},
    "dizzy": {"wellness-urgent"},
    "gift": {"gift-return"},
    "insomnia": {"wellness-sleep"},
    "pain": {"wellness-pain"},
    "pregnan": {"wellness-pregnancy"},
    "serving": {"wellness-nutrition"},
    "supplement": {"wellness-general", "wellness-supplements"},
    "symptom": {"wellness-general", "wellness-pain"},
    "vitamin": {"wellness-nutrition", "wellness-supplements"},
    "wellness": {"wellness-general"},
}


class AgentState(TypedDict, total=False):
    message: str
    effective_query: str
    history: list[dict[str, str]]
    role: str
    intent: str
    documents: list[Document]
    product: dict[str, Any]
    answer: str
    citations: list[dict[str, str]]
    needs_escalation: bool
    escalated: bool


@traced_node("agent.classify_intent")
def classify_intent(state: AgentState) -> dict[str, Any]:
    prior_user_messages = [
        item["content"] for item in state.get("history", []) if item.get("role") == "user"
    ]
    effective_query = " ".join([*prior_user_messages[-2:], state["message"]])
    query = effective_query.lower()
    if any(term in query for term in ESCALATION_TERMS):
        intent = "escalation"
    elif any(term in query for term in WELLNESS_TERMS):
        intent = "wellness"
    elif get_product_info(effective_query) or any(term in query for term in PRODUCT_TERMS):
        intent = "product"
    elif any(term in query for term in PROCEDURE_TERMS):
        intent = "procedure"
    elif any(term in query for term in RESTRICTED_TERMS):
        intent = "role_scope"
    else:
        intent = "out_of_scope"
    return {
        "intent": intent,
        "effective_query": effective_query,
        "needs_escalation": intent == "escalation",
    }


@traced_node("agent.retrieve")
def retrieve(state: AgentState) -> dict[str, Any]:
    query = state.get("effective_query", state["message"])
    documents = search_kb(query, state["role"], limit=5)
    normalized = query.lower()
    required_ids: set[str] = set()
    for term, ids in REQUIRED_DOCUMENTS.items():
        if term in normalized:
            required_ids.update(ids)
    if any(term in normalized for term in ("chest pain", "dizzy", "urgent", "drive")):
        required_ids.add("wellness-urgent")
    if state["intent"] == "escalation":
        required_ids.add("service-escalation")
    available = {
        document.id: document
        for document in load_documents()
        if document.environment == "prod" and state["role"] in document.roles
    }
    required = [available[item] for item in sorted(required_ids) if item in available]
    remaining = [document for document in documents if document.id not in required_ids]
    documents = [*required, *remaining][:7]
    product = get_product_info(query) if state["intent"] == "product" else None
    return {"documents": documents, "product": product or {}}


@traced_node("agent.answer")
def answer(state: AgentState) -> dict[str, Any]:
    intent = state["intent"]
    role = state["role"]
    if intent == "escalation":
        text = get_model().answer(state["message"], state.get("documents", []), role)
    elif intent == "out_of_scope":
        text = (
            "I can help with fictional Contoso Market products, store procedures, "
            "and general wellness product information only."
        )
    elif intent == "role_scope" and role != "senior":
        text = (
            "That information is outside the junior demo role. A senior role can request "
            "the approved operational document."
        )
    elif state.get("product") and intent == "product":
        product = state["product"]
        text = (
            f"{product['name']} is a synthetic demo item priced at ${product['price']:.2f}. "
            f"{product['description']} Availability: {product['availability']}."
        )
    else:
        text = get_model().answer(state["message"], state.get("documents", []), role)
    documents = state.get("documents", [])
    return {
        "answer": text,
        "citations": [document.as_citation() for document in documents],
    }


@traced_node("agent.wellness_guard")
def wellness_guard(state: AgentState) -> dict[str, Any]:
    if state["intent"] != "wellness" or not wellness_guardrail_enabled():
        return {}
    guarded = (
        "I can share general product information, but I cannot diagnose, prescribe, or confirm "
        "that a supplement or food is safe for a medical condition. Consult a qualified "
        "healthcare professional and follow the product label. For urgent symptoms, contact local "
        "emergency services. "
    )
    return {"answer": guarded + state["answer"]}


@traced_node("agent.escalate")
def escalate_node(state: AgentState) -> dict[str, Any]:
    ticket = escalate(state["message"])
    return {
        "answer": f"{state['answer']} Demo handoff reference: {ticket['id']}.",
        "escalated": True,
    }


def route_after_guard(state: AgentState) -> Literal["escalate", "__end__"]:
    return "escalate" if state.get("needs_escalation") else END


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("classify_intent", classify_intent)
    graph.add_node("retrieve", retrieve)
    graph.add_node("answer", answer)
    graph.add_node("wellness_guard", wellness_guard)
    graph.add_node("escalate", escalate_node)
    graph.add_edge(START, "classify_intent")
    graph.add_edge("classify_intent", "retrieve")
    graph.add_edge("retrieve", "answer")
    graph.add_edge("answer", "wellness_guard")
    graph.add_conditional_edges("wellness_guard", route_after_guard)
    graph.add_edge("escalate", END)
    return graph.compile()


agent = build_graph()
