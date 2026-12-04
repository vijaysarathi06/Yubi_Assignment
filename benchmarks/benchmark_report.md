# VoiceGuard Load Benchmark Report

## 1. Workload Model (100,000 Daily Calls)
- **Daily Volume**: 100,000 calls/day = **1.16 calls/sec** average.
- **Peak Multiplier (5x)**: **5.79 calls/sec**.
- **10x Burst Multiplier**: **11.57 calls/sec**.

## 2. Test Environment & Configuration
- **OS / Hardware**: Windows 10 (`Windows-10-10.0.19045-SP0`), 8 CPU cores
- **Runtime**: Python `3.13.5`, single `uvicorn` worker, `AI_PROVIDER=mock`
- **Database**: Local SQLite (`aiosqlite` with WAL mode) — *note: PostgreSQL 16 (`asyncpg`) is configured in `docker-compose.yml` for production*
- **Dataset**: 100 requests per concurrency level (`c = 1, 10, 25, 50`), mix of compliant and violating 2–3 turn transcripts
- **Command**: `python benchmarks/load_test.py --url http://127.0.0.1:8000 --requests 100 --concurrency 1,10,25,50`

## 3. Measured Results (Local Single-Worker + SQLite)

| Concurrency | Requests | Errors | Throughput (calls/s) | Avg (ms) | P50 (ms) | P95 (ms) | P99 (ms) | Client RSS (MB) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 100 | 0 | 16.98 | 58.84 | 54.02 | 77.70 | 133.89 | 36.77 |
| 10 | 100 | 0 | 26.62 | 333.58 | 107.48 | 1949.17 | 3321.84 | 38.28 |
| 25 | 100 | 0 | 22.11 | 891.23 | 140.93 | 3926.29 | 4358.79 | 40.74 |
| 50 | 100 | 0 | 23.02 | 1482.03 | 995.96 | 3729.24 | 4160.94 | 43.64 |

## 4. Analysis: Measured vs. Theoretical vs. Production Projection
- **Measured Capacity**: Even on a single Uvicorn worker with SQLite, VoiceGuard sustained **26.62 calls/sec** at `c=10` with **0 errors**, exceeding the 100k/day average (**1.16 calls/s**) by **~23x** and a 5x peak (**5.79 calls/s**) by **~4.6x**.
- **Observed Bottleneck**: Above `c=10`, SQLite's single-writer lock serialized commits, increasing P95 latency from `77.7 ms` (`c=1`) to `3.93 s` (`c=25`).
- **Projected Production Capacity (10x Workload)**: With PostgreSQL 16 (`asyncpg` pool) + 4 stateless Uvicorn workers + Redis/Kafka queue decoupling for external LLM calls (when `AI_PROVIDER=openai`), row-level locking replaces file-level write locking, projecting **100+ calls/sec** (sufficient for >8.6M daily calls).
