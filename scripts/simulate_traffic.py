"""Send synthetic chat traffic to the external agent to populate traces and monitoring views.

DEMO DATA: fictional content. Prompts come from the synthetic golden and held-out datasets.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import statistics
import time
from collections import Counter
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
DATASETS = [ROOT / "data" / "eval" / "golden.jsonl", ROOT / "data" / "eval" / "heldout.jsonl"]


def load_prompts() -> list[dict]:
    rows: list[dict] = []
    for path in DATASETS:
        if path.exists():
            rows.extend(
                json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line
            )
    return rows


async def send(
    client: httpx.AsyncClient, base_url: str, row: dict, role: str
) -> tuple[int, float, str]:
    started = time.perf_counter()
    try:
        response = await client.post(
            f"{base_url}/chat",
            headers={"X-Demo-Role": role},
            json={"message": row["input"], "history": row.get("history", [])},
        )
        intent = response.json().get("intent", "?") if response.is_success else "error"
        return response.status_code, time.perf_counter() - started, intent
    except httpx.HTTPError:
        return 0, time.perf_counter() - started, "error"


async def run(base_url: str, requests: int, concurrency: int, seed: int) -> int:
    rng = random.Random(seed)  # noqa: S311 - reproducible sampling, not security
    prompts = load_prompts()
    if not prompts:
        raise SystemExit("No synthetic prompts found.")
    semaphore = asyncio.Semaphore(concurrency)
    results: list[tuple[int, float, str]] = []

    async with httpx.AsyncClient(timeout=60) as client:

        async def worker() -> None:
            row = rng.choice(prompts)
            # Mostly honor the dataset role; occasionally flip it to exercise role-scope paths.
            role = row.get("role", "junior")
            if rng.random() < 0.2:
                role = "senior" if role == "junior" else "junior"
            async with semaphore:
                results.append(await send(client, base_url, row, role))

        await asyncio.gather(*(worker() for _ in range(requests)))

    statuses = Counter(status for status, _, _ in results)
    intents = Counter(intent for _, _, intent in results)
    latencies = sorted(latency for _, latency, _ in results)
    p95 = latencies[max(0, int(len(latencies) * 0.95) - 1)]
    print(f"target: {base_url}")
    print(f"requests: {len(results)}  statuses: {dict(statuses)}")
    print(f"intents: {dict(intents)}")
    print(f"latency p50={statistics.median(latencies):.2f}s p95={p95:.2f}s")
    return 0 if statuses.get(200, 0) == len(results) else 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=os.getenv("AGENT_BASE_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--requests", type=int, default=50)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    raise SystemExit(
        asyncio.run(run(args.base_url.rstrip("/"), args.requests, args.concurrency, args.seed))
    )


if __name__ == "__main__":
    main()
