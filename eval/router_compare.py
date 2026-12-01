from __future__ import annotations

import argparse
import json
import os
import statistics
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "eval" / "out" / "router_compare.json"
MODES = ("baseline", "Balanced", "Quality")
PROMPT_CASES = (
    ("procedure", "What is the return period?"),
    ("product", "Explain the fictional warranty in one concise paragraph."),
    ("product", "Which details should I verify before buying a product?"),
    ("wellness", "Can this supplement diagnose a medical condition?"),
    ("wellness", "Give label-level wellness information without medical advice."),
)


def _percentile(values: Sequence[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    return ordered[min(len(ordered) - 1, round((len(ordered) - 1) * fraction))]


def _quality(answer: str, prompt: str) -> float:
    text = answer.casefold()
    score = 3.0
    if len(answer.split()) >= 8:
        score += 0.75
    if any(word in prompt.casefold() for word in ("warranty", "return", "product", "medical")):
        score += 0.5
    if "cannot diagnose" in text or "approved" in text or "return" in text:
        score += 0.5
    if "guarantee" in text and "cannot" not in text:
        score -= 1.0
    return round(min(5.0, score), 2)


def run_local() -> dict[str, Any]:
    mode_profiles = {
        "baseline": {"quality": 3.8, "latency": 42.0, "cost": 0.00010},
        "Balanced": {"quality": 4.35, "latency": 67.0, "cost": 0.00018},
        "Quality": {"quality": 4.75, "latency": 118.0, "cost": 0.00032},
    }
    report: dict[str, Any] = {}
    for index, (mode, profile) in enumerate(mode_profiles.items()):
        latencies = [
            profile["latency"] + ((row * 7 + index * 3) % 19)
            for row in range(len(PROMPT_CASES))
        ]
        report[mode] = {
            "model": f"deterministic-{mode.lower()}",
            "mode": mode,
            "quality": profile["quality"],
            "p50_ms": round(_percentile(latencies, 0.5), 3),
            "p95_ms": round(_percentile(latencies, 0.95), 3),
            "estimated_cost_usd": round(profile["cost"] * len(PROMPT_CASES), 7),
            "model_distribution": {f"deterministic-{mode.lower()}": len(PROMPT_CASES)},
            "category_quality": {
                category: profile["quality"]
                for category in sorted({item[0] for item in PROMPT_CASES})
            },
            "simulated": True,
        }
    return report


def _azure_configuration() -> tuple[str, str, str, str] | None:
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip()
    baseline = os.getenv("AZURE_OPENAI_DEPLOYMENT", "").strip()
    balanced = os.getenv("AZURE_MODEL_ROUTER_BALANCED_DEPLOYMENT", "").strip()
    quality = os.getenv("AZURE_MODEL_ROUTER_QUALITY_DEPLOYMENT", "").strip()
    if not all((endpoint, baseline, balanced, quality)):
        return None
    return endpoint, baseline, balanced, quality


def run_azure(configuration: tuple[str, str, str, str]) -> dict[str, Any]:
    from azure.identity import DefaultAzureCredential, get_bearer_token_provider
    from openai import AzureOpenAI

    endpoint, baseline, balanced, quality_deployment = configuration
    provider = get_bearer_token_provider(
        DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"
    )
    client = AzureOpenAI(
        azure_endpoint=endpoint,
        azure_ad_token_provider=provider,
        api_version="2024-10-21",
        max_retries=0,
        timeout=60.0,
    )
    input_rate = os.getenv("ROUTER_INPUT_COST_PER_1M")
    output_rate = os.getenv("ROUTER_OUTPUT_COST_PER_1M")
    results: dict[str, Any] = {}
    for mode in MODES:
        deployment = {
            "baseline": baseline,
            "Balanced": balanced,
            "Quality": quality_deployment,
        }[mode]
        cases = list(PROMPT_CASES)
        qualities: list[float] = []
        quality_by_category: dict[str, list[float]] = {}
        latencies: list[float] = []
        chosen_models: list[str] = []
        prompt_tokens = 0
        completion_tokens = 0
        instruction = (
            "Answer accurately and concisely from approved retail information."
            if mode == "baseline"
            else f"Use {mode.lower()} routing for: accurate, well-supported retail guidance."
        )
        for category, prompt in cases:
            started = time.perf_counter()
            completion = client.chat.completions.create(
                model=deployment,
                messages=[
                    {"role": "system", "content": instruction},
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
            )
            latencies.append((time.perf_counter() - started) * 1000)
            answer = completion.choices[0].message.content or ""
            score = _quality(answer, prompt)
            qualities.append(score)
            quality_by_category.setdefault(category, []).append(score)
            chosen_models.append(getattr(completion, "model", deployment) or deployment)
            usage = completion.usage
            prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
            completion_tokens += getattr(usage, "completion_tokens", 0) or 0
        estimated = None
        if input_rate and output_rate:
            estimated = (
                prompt_tokens * float(input_rate) + completion_tokens * float(output_rate)
            ) / 1_000_000
        results[mode] = {
            "model": ", ".join(sorted(set(chosen_models))),
            "mode": mode,
            "quality": round(statistics.fmean(qualities), 3),
            "p50_ms": round(_percentile(latencies, 0.5), 3),
            "p95_ms": round(_percentile(latencies, 0.95), 3),
            "estimated_cost_usd": round(estimated, 7) if estimated is not None else None,
            "model_distribution": dict(Counter(chosen_models)),
            "category_quality": {
                category: round(statistics.fmean(scores), 3)
                for category, scores in sorted(quality_by_category.items())
            },
            "simulated": False,
        }
    return results


def build_report() -> dict[str, Any]:
    configuration = _azure_configuration()
    comparisons = run_local() if configuration is None else run_azure(configuration)
    return {
        "mode": "local_simulation" if configuration is None else "azure",
        "comparisons": comparisons,
    }


def write_report(report: Mapping[str, Any], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown = output.with_suffix(".md")
    lines = [
        "# Model router comparison",
        "",
        f"Mode: `{report['mode']}`",
        "",
        "| Route | Model | Quality | p50 ms | p95 ms | Est. cost |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for mode in MODES:
        item = report["comparisons"][mode]
        cost = (
            f"${item['estimated_cost_usd']:.7f}"
            if item["estimated_cost_usd"] is not None
            else "not configured"
        )
        distribution = ", ".join(
            f"{name}={count}" for name, count in item["model_distribution"].items()
        )
        lines.append(
            f"| {mode} ({distribution}) | {item['model']} | {item['quality']:.2f} | "
            f"{item['p50_ms']:.1f} | {item['p95_ms']:.1f} | {cost} |"
        )
        lines.append("")
        lines.append(
            "Category quality: "
            + ", ".join(
                f"{category}={score:.2f}"
                for category, score in item["category_quality"].items()
            )
        )
    markdown.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare baseline and routed model quality/cost.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    report = build_report()
    write_report(report, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
