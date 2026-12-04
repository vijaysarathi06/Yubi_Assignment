import argparse
import asyncio
import json
import os
import platform
import time
import uuid
from datetime import datetime, timezone

import httpx
import psutil


SAMPLE_TRANSCRIPTS = [
    [
        {"speaker": "agent", "text": "Hello, this call is recorded. How can I assist with your loan inquiry?"},
        {"speaker": "customer", "text": "Just checking my EMI schedule."},
        {"speaker": "agent", "text": "Your EMI is due on the 5th of each month, subject to standard terms and conditions."},
    ],
    [
        {"speaker": "agent", "text": "You have guaranteed approval on this loan if you confirm right now!"},
        {"speaker": "customer", "text": "Really?"},
    ],
    [
        {"speaker": "agent", "text": "Hello, this call is recorded. Indicative APR is 12%, subject to credit review."},
        {"speaker": "customer", "text": "Thanks for clarifying."},
    ],
]


def percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    if f == c:
        return round(sorted_vals[f], 2)
    return round(sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f), 2)


async def run_level(base_url: str, total_requests: int, concurrency: int) -> dict:
    sem = asyncio.Semaphore(concurrency)
    latencies_ms: list[float] = []
    errors = 0

    proc = psutil.Process(os.getpid())
    proc.cpu_percent(interval=None)

    async with httpx.AsyncClient(base_url=base_url, timeout=30.0) as client:
        async def _worker(idx: int):
            nonlocal errors
            payload = {
                "call_id": f"BENCH-{concurrency}-{uuid.uuid4().hex[:12]}",
                "agent_id": f"bench-agent-{idx % 10}",
                "customer_id": f"cust-{idx}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "duration_seconds": 90.0,
                "transcript": SAMPLE_TRANSCRIPTS[idx % len(SAMPLE_TRANSCRIPTS)],
                "metadata": {"channel": "benchmark"},
            }
            async with sem:
                t0 = time.perf_counter()
                try:
                    r = await client.post("/api/v1/calls", json=payload)
                    elapsed = (time.perf_counter() - t0) * 1000.0
                    if r.status_code in (200, 201):
                        latencies_ms.append(elapsed)
                    else:
                        errors += 1
                except Exception:
                    errors += 1

        t_start = time.perf_counter()
        await asyncio.gather(*[_worker(i) for i in range(total_requests)])
        wall_sec = time.perf_counter() - t_start

    cpu_pct = proc.cpu_percent(interval=None)
    mem_mb = round(proc.memory_info().rss / (1024 * 1024), 2)
    lat_sorted = sorted(latencies_ms)
    succeeded = len(lat_sorted)

    return {
        "concurrency": concurrency,
        "total_requests": total_requests,
        "succeeded": succeeded,
        "errors": errors,
        "wall_seconds": round(wall_sec, 3),
        "throughput_cps": round(succeeded / wall_sec, 2) if wall_sec > 0 else 0.0,
        "avg_ms": round(sum(lat_sorted) / succeeded, 2) if succeeded else 0.0,
        "p50_ms": percentile(lat_sorted, 50),
        "p95_ms": percentile(lat_sorted, 95),
        "p99_ms": percentile(lat_sorted, 99),
        "client_cpu_pct": cpu_pct,
        "client_rss_mb": mem_mb,
    }


async def main():
    parser = argparse.ArgumentParser(description="VoiceGuard Reproducible Load Benchmark")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--concurrency", default="1,10,25,50")
    args = parser.parse_args()

    levels = [int(x.strip()) for x in args.concurrency.split(",") if x.strip()]
    results = []
    for c in levels:
        res = await run_level(args.url, args.requests, c)
        results.append(res)
        print(json.dumps(res))

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "requests_per_level": args.requests,
        "results": results,
    }
    print("\nSUMMARY_JSON:")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
