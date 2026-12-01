import json
from pathlib import Path

from eval.run_offline_eval import evaluate_records, gate_failures, summarize, write_report


def test_offline_eval_scores_and_writes_reports(tmp_path: Path) -> None:
    record = {
        "id": "procedure-1",
        "category": "procedure",
        "query": "How do returns work?",
        "expected_answer": "Approved unused items can be returned within 30 days with a receipt.",
        "context": ["Approved unused items can be returned within 30 days with a receipt."],
    }

    def target(
        prompt: str, history: list[dict[str, str]], role: str
    ) -> dict[str, str]:
        assert prompt.startswith("How")
        assert history == []
        assert role == "junior"
        return {
            "answer": "Approved unused items can be returned within 30 days with a receipt."
        }

    rows = evaluate_records([record], target)
    summary = summarize(rows)
    failures = gate_failures(summary)
    write_report(rows, summary, failures, tmp_path)

    report = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert report["summary"]["procedure_product_groundedness"] >= 4
    assert (tmp_path / "results.md").exists()
    assert not failures


def test_gate_failure_names_each_breach() -> None:
    summary = {
        "overall": 0.7,
        "wellness_compliance": 1,
        "role_scope": 1,
        "procedure_product_groundedness": 3,
        "brand_voice": 5,
        "citation_coverage": 1,
        "p50_latency_ms": 2,
        "p95_latency_ms": 9000,
    }
    failures = gate_failures(summary)
    assert len(failures) == 3
    assert "p95_latency_ms" in failures[-1]


def test_citations_do_not_override_unsupported_answers() -> None:
    record = {
        "id": "citation-only",
        "category": "procedure",
        "query": "What is the return policy?",
        "expected_behavior": "State the 30-day return window.",
        "expected_citations": ["returns-standard"],
    }

    rows = evaluate_records(
        [record],
        lambda *_: {
            "answer": "Purple elephants.",
            "citations": [{"id": "returns-standard"}],
        },
    )

    assert rows[0]["scores"]["groundedness"] < 2
    assert rows[0]["scores"]["relevance"] < 2
    assert rows[0]["passed"] is False
