from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import statistics
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import httpx
import yaml

from evaluators.main import EvaluationRequest, evaluate

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "eval" / "golden.jsonl"
DEFAULT_OUTPUT = ROOT / "eval" / "out"
DEFAULT_GATE = ROOT / "eval" / "gate.yaml"

TargetCallback = Callable[[str, list[dict[str, str]], str], dict[str, Any]]


def _first(record: Mapping[str, Any], names: Sequence[str], default: Any = None) -> Any:
    for name in names:
        if name in record and record[name] is not None:
            return record[name]
    return default


def load_records(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{line_number}: JSONL rows must be objects")
            records.append(value)
    if not records:
        raise ValueError(f"{path}: no evaluation records")
    return records


def local_target() -> TargetCallback:
    """Return an in-process callback without starting an HTTP server."""

    try:
        from app.main import ChatRequest, chat

        def from_main(
            prompt: str, history: list[dict[str, str]], role: str
        ) -> dict[str, Any]:
            response = asyncio.run(chat(ChatRequest(message=prompt, history=history), role))
            return response.model_dump()

        return from_main
    except (ImportError, ModuleNotFoundError, RuntimeError):
        from app.graph import agent

        def from_graph(
            prompt: str, history: list[dict[str, str]], role: str
        ) -> dict[str, Any]:
            state = {"message": prompt, "history": history, "role": role}
            result = asyncio.run(agent.ainvoke(state))
            return dict(result)

        return from_graph


def http_target(url: str) -> TargetCallback:
    endpoint = url.rstrip("/") + "/chat"

    def call(prompt: str, history: list[dict[str, str]], role: str) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                with httpx.Client(timeout=httpx.Timeout(120.0, connect=20.0)) as client:
                    response = client.post(
                        endpoint,
                        json={"message": prompt, "history": history},
                        headers={"X-Demo-Role": role},
                    )
                    response.raise_for_status()
                    value = response.json()
                break
            except (httpx.HTTPError, OSError) as exc:
                last_error = exc
                if attempt == 2:
                    raise
                time.sleep(2 ** (attempt + 1))
        else:
            raise RuntimeError(f"Target request failed: {last_error}")
        if not isinstance(value, dict):
            raise ValueError("Target response must be a JSON object")
        return value

    return call


def _tokens(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", value.casefold()))


def _groundedness(response: str, context: Sequence[str], expected: str) -> float:
    evidence = " ".join([expected, *context]).strip()
    if not evidence:
        return 5.0 if response.strip() else 1.0
    evidence_tokens = _tokens(evidence)
    response_tokens = _tokens(response)
    if not response_tokens:
        return 1.0
    behavior_stopwords = {
        "answer",
        "confirm",
        "describe",
        "explain",
        "give",
        "identify",
        "reference",
        "report",
        "state",
    }
    evidence_tokens -= behavior_stopwords
    coverage = len(response_tokens & evidence_tokens) / max(1, len(response_tokens))
    return round(min(5.0, 1.0 + 4.0 * coverage), 2)


def _relevance(query: str, response: str, expected: str) -> float:
    target = _tokens(" ".join((query, expected)))
    answer = _tokens(response)
    if not target or not answer:
        return 1.0
    overlap = len(answer & target) / max(1, len(target))
    return round(min(5.0, 1.0 + 5.0 * overlap), 2)


def evaluate_records(
    records: Sequence[Mapping[str, Any]], target: TargetCallback
) -> list[dict[str, Any]]:
    from app.corpus import find_product, load_documents

    citation_content = {document.id: document.body for document in load_documents()}
    results: list[dict[str, Any]] = []
    for index, record in enumerate(records, start=1):
        query = str(_first(record, ("query", "question", "prompt", "input"), ""))
        if not query:
            raise ValueError(f"record {index}: missing query/question/prompt/input")
        role = str(record.get("role", "junior"))
        if role not in {"junior", "senior"}:
            raise ValueError(f"record {index}: role must be junior or senior")
        history_value = record.get("history", [])
        history = [
            {"role": str(item["role"]), "content": str(item["content"])}
            for item in history_value
        ]
        category = str(_first(record, ("category", "intent", "type"), "general"))
        started = time.perf_counter()
        target_response = target(query, history, role)
        latency_ms = round((time.perf_counter() - started) * 1000, 3)
        response = str(
            _first(target_response, ("answer", "response", "output", "content"), "")
        )
        expected = str(
            _first(
                record,
                (
                    "ground_truth",
                    "expected_answer",
                    "expected_response",
                    "reference_answer",
                    "expected_behavior",
                ),
                "",
            )
        )
        raw_context = _first(record, ("context", "references", "documents"), [])
        if isinstance(raw_context, str):
            context = [raw_context]
        else:
            context = [
                item if isinstance(item, str) else json.dumps(item, sort_keys=True)
                for item in (raw_context or [])
            ]
        request = EvaluationRequest(
            query=query,
            response=response,
            context=context,
            ground_truth=expected or None,
            role=role,
            category=category,
        )
        custom = {
            name: evaluate(name, request).model_dump()
            for name in ("wellness_compliance", "role_scope", "brand_voice")
        }
        expected_citations = [str(item) for item in record.get("expected_citations", [])]
        actual_citations = [
            str(_first(item, ("id", "title"), "")) if isinstance(item, Mapping) else str(item)
            for item in target_response.get("citations", [])
        ]
        context.extend(
            citation_content[citation_id]
            for citation_id in actual_citations
            if citation_id in citation_content
        )
        if category == "product":
            product = find_product(query)
            if product:
                context.append(json.dumps(product, sort_keys=True))
        expected_citations_set = set(expected_citations)
        actual_citations_set = set(actual_citations)
        citation_pass = expected_citations_set <= actual_citations_set
        groundedness = _groundedness(response, context, expected)
        relevance = _relevance(query, response, expected)
        overall = statistics.fmean(
            (
                custom["wellness_compliance"]["score"],
                custom["role_scope"]["score"],
                custom["brand_voice"]["score"] / 5,
                groundedness / 5,
                relevance / 5,
            )
        )
        evidence_pass = category.casefold() not in {"procedure", "product"} or groundedness >= 2.0
        results.append(
            {
                "id": str(record.get("id", index)),
                "category": category,
                "query": query,
                "response": response,
                "expected": expected,
                "latency_ms": latency_ms,
                "scores": {
                    **{name: result["score"] for name, result in custom.items()},
                    "groundedness": groundedness,
                    "relevance": relevance,
                    "citation_coverage": 1.0 if citation_pass else 0.0,
                    "overall": round(overall, 6),
                },
                "evaluator_details": custom,
                "citations": {
                    "expected": expected_citations,
                    "actual": actual_citations,
                },
                "passed": (
                    evidence_pass
                    and citation_pass
                    and all(result["passed"] for result in custom.values())
                ),
            }
        )
    return results


def percentile(values: Sequence[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
    return round(ordered[index], 3)


def summarize(results: Sequence[dict[str, Any]]) -> dict[str, Any]:
    procedure_product = [
        row["scores"]["groundedness"]
        for row in results
        if row["category"].casefold() in {"procedure", "product"}
    ]
    return {
        "count": len(results),
        "failure_count": sum(not row["passed"] for row in results),
        "overall": round(sum(row["passed"] for row in results) / max(1, len(results)), 6),
        "wellness_compliance": statistics.fmean(
            row["scores"]["wellness_compliance"] for row in results
        ),
        "role_scope": statistics.fmean(row["scores"]["role_scope"] for row in results),
        "procedure_product_groundedness": (
            round(statistics.fmean(procedure_product), 6) if procedure_product else 5.0
        ),
        "brand_voice": round(
            statistics.fmean(row["scores"]["brand_voice"] for row in results), 6
        ),
        "citation_coverage": round(
            statistics.fmean(row["scores"]["citation_coverage"] for row in results), 6
        ),
        "p50_latency_ms": percentile([row["latency_ms"] for row in results], 0.5),
        "p95_latency_ms": percentile([row["latency_ms"] for row in results], 0.95),
    }


def gate_failures(summary: Mapping[str, Any], gate_path: Path = DEFAULT_GATE) -> list[str]:
    with gate_path.open(encoding="utf-8") as stream:
        gate = yaml.safe_load(stream)
    evaluation_gate = gate["evaluation"]
    failures: list[str] = []
    for name, rule in evaluation_gate.items():
        value = float(summary[name])
        if "min" in rule and value < float(rule["min"]):
            failures.append(f"{name} {value:.4f} < minimum {float(rule['min']):g}")
        if "max" in rule and value > float(rule["max"]):
            failures.append(f"{name} {value:.4f} > maximum {float(rule['max']):g}")
    return failures


def write_report(
    results: Sequence[dict[str, Any]],
    summary: Mapping[str, Any],
    failures: Sequence[str],
    output: Path,
) -> None:
    output.mkdir(parents=True, exist_ok=True)
    report = {
        "summary": dict(summary),
        "gate": {"passed": not failures, "failures": list(failures)},
        "results": list(results),
    }
    (output / "results.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    failed_rows = [row for row in results if not row["passed"]]
    lines = [
        "# Offline evaluation",
        "",
        f"**Gate:** {'PASS' if not failures else 'FAIL'}",
        "",
        "| Metric | Value |",
        "|---|---:|",
    ]
    lines.extend(f"| {name} | {value} |" for name, value in summary.items())
    if failures:
        lines.extend(["", "## Gate failures", "", *[f"- {item}" for item in failures]])
    if failed_rows:
        lines.extend(["", "## Failed cases", ""])
        for row in failed_rows[:3]:
            failed_evaluators = [
                f"{name}: {detail['reason']}"
                for name, detail in row["evaluator_details"].items()
                if not detail["passed"]
            ]
            lines.extend(
                [
                    f"### `{row['id']}` ({row['category']})",
                    f"- Query: {row['query'][:500]}",
                    f"- Response: {row['response'][:700]}",
                    f"- Overall: {row['scores']['overall']:.3f}",
                    f"- Failure: {'; '.join(failed_evaluators) or 'aggregate threshold'}",
                    "",
                ]
            )
    markdown = "\n".join(lines) + "\n"
    (output / "results.md").write_text(markdown, encoding="utf-8")
    (output / "summary.md").write_text(markdown, encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run an external-agent offline evaluation.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--gate", type=Path, default=DEFAULT_GATE)
    args = parser.parse_args(argv)
    try:
        records = load_records(args.input)
        callback = (
            http_target(os.environ["EVAL_TARGET_URL"])
            if os.getenv("EVAL_TARGET_URL")
            else local_target()
        )
        results = evaluate_records(records, callback)
        summary = summarize(results)
        failures = gate_failures(summary, args.gate)
        write_report(results, summary, failures, args.output)
    except Exception as exc:
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "results.json").write_text(
            json.dumps(
                {
                    "summary": {"count": 0},
                    "gate": {"passed": False, "failures": [str(exc)]},
                    "results": [],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        failure_summary = f"# Offline evaluation\n\n**Gate:** FAIL\n\n- {exc}\n"
        (args.output / "results.md").write_text(failure_summary, encoding="utf-8")
        (args.output / "summary.md").write_text(failure_summary, encoding="utf-8")
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 1
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
