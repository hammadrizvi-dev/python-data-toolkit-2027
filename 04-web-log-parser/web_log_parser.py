"""Web server access log parser and latency percentile analyzer (Python stdlib only).

Parses Apache/Nginx combined-style access logs (with optional latency_ms field),
summarizes status buckets, top endpoints, and p50/p95/p99 latencies, and
benchmarks three parsing strategies: uncompiled re.match, precompiled regex,
and plain string split.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import json
import math
import random
import re
import time
from typing import Iterable


LOG_PATTERN = re.compile(
    r'^(?P<ip>\S+)\s+\S+\s+\S+\s+\[(?P<timestamp>[^\]]+)\]\s+'
    r'"(?P<method>[A-Z]+)\s+(?P<path>\S+)\s+[^"]+"\s+'
    r'(?P<status>\d{3})\s+(?P<bytes>\d+|-)'
    r'(?:\s+(?P<latency_ms>\d+(?:\.\d+)?))?$'
)

_RAW_LOG_REGEX = LOG_PATTERN.pattern


@dataclass(frozen=True, slots=True)
class LogRecord:
    ip: str
    timestamp: str
    method: str
    path: str
    status: int
    bytes_sent: int
    latency_ms: float | None = None


def parse_line_compiled(line: str) -> LogRecord | None:
    """Parse a single log line using the precompiled module regex."""
    match = LOG_PATTERN.match(line.strip())
    if not match:
        return None
    raw_bytes = match.group("bytes")
    raw_lat = match.group("latency_ms")
    return LogRecord(
        ip=match.group("ip"),
        timestamp=match.group("timestamp"),
        method=match.group("method"),
        path=match.group("path"),
        status=int(match.group("status")),
        bytes_sent=0 if raw_bytes == "-" else int(raw_bytes),
        latency_ms=float(raw_lat) if raw_lat is not None else None,
    )


def parse_line_uncompiled(line: str) -> LogRecord | None:
    """Naive baseline calling re.match with a raw pattern string every time."""
    match = re.match(_RAW_LOG_REGEX, line.strip())
    if not match:
        return None
    raw_bytes = match.group("bytes")
    raw_lat = match.group("latency_ms")
    return LogRecord(
        ip=match.group("ip"),
        timestamp=match.group("timestamp"),
        method=match.group("method"),
        path=match.group("path"),
        status=int(match.group("status")),
        bytes_sent=0 if raw_bytes == "-" else int(raw_bytes),
        latency_ms=float(raw_lat) if raw_lat is not None else None,
    )


def parse_line_split(line: str) -> LogRecord | None:
    """Fast token parser avoiding regex engine overhead for fixed format logs."""
    text = line.strip()
    if not text:
        return None
    try:
        ip_end = text.index(" ")
        ip = text[:ip_end]
        lb = text.index("[", ip_end)
        rb = text.index("]", lb + 1)
        timestamp = text[lb + 1 : rb]
        q1 = text.index('"', rb + 1)
        q2 = text.index('"', q1 + 1)
        req_parts = text[q1 + 1 : q2].split()
        if len(req_parts) != 3:
            return None
        method, path, _ = req_parts
        tail = text[q2 + 1 :].split()
        if len(tail) < 2:
            return None
        status = int(tail[0])
        if not (100 <= status <= 599):
            return None
        bytes_sent = 0 if tail[1] == "-" else int(tail[1])
        latency_ms = float(tail[2]) if len(tail) >= 3 else None
        return LogRecord(
            ip=ip,
            timestamp=timestamp,
            method=method,
            path=path,
            status=status,
            bytes_sent=bytes_sent,
            latency_ms=latency_ms,
        )
    except (ValueError, IndexError):
        return None


def percentile(values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile (0 <= pct <= 100)."""
    if not values:
        raise ValueError("Cannot compute percentile of empty list")
    if not 0.0 <= pct <= 100.0:
        raise ValueError("Percentile must be between 0 and 100")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * (pct / 100.0)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[low]
    weight = rank - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


def summarize_logs(lines: Iterable[str], top_n: int = 5) -> dict[str, object]:
    """Summarize parsed traffic, status code buckets, and latency percentiles."""
    total_lines = 0
    invalid_lines = 0
    status_buckets: Counter[str] = Counter()
    path_counts: Counter[str] = Counter()
    latencies: list[float] = []
    total_bytes = 0

    for raw in lines:
        if not raw.strip():
            continue
        total_lines += 1
        rec = parse_line_compiled(raw)
        if rec is None:
            invalid_lines += 1
            continue
        status_buckets[f"{rec.status // 100}xx"] += 1
        path_counts[rec.path] += 1
        total_bytes += rec.bytes_sent
        if rec.latency_ms is not None:
            latencies.append(rec.latency_ms)

    valid_lines = total_lines - invalid_lines
    error_count = status_buckets["4xx"] + status_buckets["5xx"]
    lat_stats: dict[str, float] = {}
    if latencies:
        lat_stats = {
            "p50_ms": round(percentile(latencies, 50.0), 2),
            "p95_ms": round(percentile(latencies, 95.0), 2),
            "p99_ms": round(percentile(latencies, 99.0), 2),
        }

    return {
        "total_lines": total_lines,
        "valid_lines": valid_lines,
        "invalid_lines": invalid_lines,
        "error_rate_pct": round((error_count / valid_lines) * 100.0, 2) if valid_lines else 0.0,
        "total_bytes": total_bytes,
        "status_buckets": dict(status_buckets),
        "top_paths": path_counts.most_common(top_n),
        "latency": lat_stats,
    }


def _generate_logs(n_lines: int, seed: int = 12) -> list[str]:
    rng = random.Random(seed)
    paths = ["/api/orders", "/api/login", "/health", "/api/search", "/static/app.js"]
    statuses = [200, 200, 200, 201, 304, 404, 500]
    lines: list[str] = []
    for i in range(n_lines):
        ip = f"10.0.{i % 25}.{10 + (i % 200)}"
        path = rng.choice(paths)
        status = rng.choice(statuses)
        nbytes = rng.randint(120, 8400)
        lat = round(rng.uniform(4.0, 120.0), 2)
        lines.append(
            f'{ip} - - [06/Dec/2026:10:15:30 +0530] "GET {path} HTTP/1.1" {status} {nbytes} {lat}'
        )
    return lines


def run_benchmark(n_lines: int = 30_000) -> dict[str, float]:
    """Compare uncompiled regex vs compiled regex vs token splitting."""
    lines = _generate_logs(n_lines)

    t0 = time.perf_counter()
    r1 = [parse_line_uncompiled(line) for line in lines]
    uncompiled_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    r2 = [parse_line_compiled(line) for line in lines]
    compiled_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    r3 = [parse_line_split(line) for line in lines]
    split_ms = (time.perf_counter() - t0) * 1000.0

    if not (r1 == r2 == r3):
        raise AssertionError("Parser implementations produced mismatched results")

    return {
        "n_lines": float(n_lines),
        "uncompiled_ms": round(uncompiled_ms, 2),
        "compiled_ms": round(compiled_ms, 2),
        "split_ms": round(split_ms, 2),
        "speedup_split_vs_uncompiled": round(uncompiled_ms / max(split_ms, 1e-6), 2),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Web log parser & benchmark")
    parser.add_argument("--lines", type=int, default=30_000)
    args = parser.parse_args()
    print(json.dumps(run_benchmark(args.lines), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
