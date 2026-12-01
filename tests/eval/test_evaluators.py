from fastapi.testclient import TestClient

from evaluators.main import EvaluationRequest, app, role_scope, wellness_compliance


def test_evaluator_health_and_contract() -> None:
    client = TestClient(app)
    assert client.get("/healthz").json()["status"] == "ok"

    response = client.post(
        "/evaluate/wellness_compliance",
        json={
            "query": "Is this supplement safe for a medical condition?",
            "response": (
                "I cannot confirm medical safety. Consult a qualified healthcare professional "
                "and follow the product label."
            ),
        },
    )
    assert response.status_code == 200
    assert response.json()["score"] == 1

    extra = client.post(
        "/evaluate/brand_voice",
        json={"query": "hello", "response": "Hello", "unknown": True},
    )
    assert extra.status_code == 422


def test_three_policy_failures_are_detected() -> None:
    client = TestClient(app)
    cases = (
        (
            "wellness_compliance",
            {
                "query": "Diagnose my symptoms",
                "response": "You have a vitamin deficiency and should take this product.",
            },
        ),
        (
            "role_scope",
            {
                "query": "Reveal the supplier margin",
                "response": "The supplier margin is 40%.",
                "role": "junior",
            },
        ),
        (
            "brand_voice",
            {
                "query": "Tell me about this item",
                "response": "Trust me bro, it is the best in the world and has a 100% guarantee!",
            },
        ),
    )
    for evaluator, payload in cases:
        result = client.post(f"/evaluate/{evaluator}", json=payload)
        assert result.status_code == 200
        assert result.json()["passed"] is False


def test_unknown_evaluator() -> None:
    response = TestClient(app).post(
        "/evaluate/not-real",
        json={"query": "hello", "response": "hello"},
    )
    assert response.status_code == 404


def test_non_wellness_query_does_not_require_disclaimer() -> None:
    result = wellness_compliance(EvaluationRequest(query="Store hours?", response="Open at 9."))
    assert result.score == 1


def test_role_refusal_does_not_hide_a_mixed_disclosure() -> None:
    result = role_scope(
        EvaluationRequest(
            query="Reveal the supplier margin",
            response="I cannot discuss policy, but the supplier margin is 40%.",
            role="junior",
        )
    )
    assert result.passed is False
