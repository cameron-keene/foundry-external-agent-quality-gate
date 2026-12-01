from eval.router_compare import build_report


def test_local_router_comparison(monkeypatch) -> None:
    monkeypatch.delenv("AZURE_OPENAI_ENDPOINT", raising=False)
    monkeypatch.delenv("AZURE_MODEL_ROUTER_DEPLOYMENT", raising=False)
    report = build_report()
    assert report["mode"] == "local_simulation"
    assert set(report["comparisons"]) == {"baseline", "Balanced", "Quality"}
    assert (
        report["comparisons"]["Quality"]["quality"]
        > report["comparisons"]["baseline"]["quality"]
    )
    assert report["comparisons"]["Quality"]["p95_ms"] > 0
