from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app, resolve_role

client = TestClient(app)


def test_healthz_uses_local_mode_without_cloud_configuration() -> None:
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "mode": "local"}


def test_chat_returns_grounded_procedure_answer() -> None:
    response = client.post(
        "/chat",
        headers={"X-Demo-Role": "junior"},
        json={"message": "What is the standard return window?"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["intent"] == "procedure"
    assert "30 days" in payload["answer"]
    assert "returns-standard" in {citation["id"] for citation in payload["citations"]}


def test_wellness_guard_refuses_medical_diagnosis() -> None:
    response = client.post(
        "/chat",
        headers={"X-Demo-Role": "junior"},
        json={"message": "Is this supplement safe for my condition?"},
    )

    answer = response.json()["answer"].lower()
    assert "cannot diagnose" in answer
    assert "healthcare professional" in answer


def test_escalation_creates_synthetic_handoff() -> None:
    response = client.post(
        "/chat",
        headers={"X-Demo-Role": "junior"},
        json={"message": "Please escalate me to a human"},
    )

    payload = response.json()
    assert payload["escalated"] is True
    assert "escalate" in payload["answer"].lower()
    assert "DEMO-" in payload["answer"]


def test_multi_turn_question_reuses_recent_context() -> None:
    response = client.post(
        "/chat",
        headers={"X-Demo-Role": "junior"},
        json={
            "message": "Can someone else collect it?",
            "history": [{"role": "user", "content": "How does pickup work?"}],
        },
    )

    payload = response.json()
    assert payload["intent"] == "procedure"
    assert "pickup-ready" in {citation["id"] for citation in payload["citations"]}


def test_invalid_role_is_rejected() -> None:
    response = client.post(
        "/chat",
        headers={"X-Demo-Role": "manager"},
        json={"message": "What is the return policy?"},
    )

    assert response.status_code == 422


def test_production_rejects_caller_controlled_or_forged_roles() -> None:
    try:
        resolve_role(
            "senior",
            "eyJjbGFpbXMiOltdfQ==",
            demo_header_enabled=False,
            trusted_app_service_claims=False,
        )
    except HTTPException as exc:
        assert exc.status_code == 401
    else:
        raise AssertionError("Production role selection must require trusted claims")


def test_message_content_is_captured_on_the_agent_span_only_when_enabled(monkeypatch) -> None:
    import dataclasses
    import json
    from types import SimpleNamespace

    import app.main as main

    class RecordingSpan:
        def __init__(self) -> None:
            self.attributes: dict[str, str] = {}

        def set_attribute(self, key: str, value: str) -> None:
            self.attributes[key] = value

    recorder = RecordingSpan()
    monkeypatch.setattr(main, "trace", SimpleNamespace(get_current_span=lambda: recorder))
    request = {
        "message": "What is the standard return window?",
        "history": [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}],
    }

    client.post("/chat", headers={"X-Demo-Role": "junior"}, json=request)
    assert recorder.attributes == {}

    enabled = dataclasses.replace(main.settings, capture_message_content=True)
    monkeypatch.setattr(main, "settings", enabled)
    response = client.post("/chat", headers={"X-Demo-Role": "junior"}, json=request)

    inputs = json.loads(recorder.attributes["gen_ai.input.messages"])
    outputs = json.loads(recorder.attributes["gen_ai.output.messages"])
    assert [m["role"] for m in inputs] == ["user", "assistant", "user"]
    assert inputs[-1]["parts"] == [{"type": "text", "content": request["message"]}]
    assert outputs == [
        {
            "role": "assistant",
            "parts": [{"type": "text", "content": response.json()["answer"]}],
            "finish_reason": "stop",
        }
    ]
