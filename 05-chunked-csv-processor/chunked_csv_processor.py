"""Chunked CSV stream processor keeping memory usage constant on large files."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import random
import tempfile
import time
import tracemalloc
from typing import Iterator


def iter_csv_chunks(path: Path, chunk_size: int = 1_000) -> Iterator[list[dict[str, str]]]:
    """Yield fixed-size row batches lazily from a CSV file without loading all rows."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        batch: list[dict[str, str]] = []
        for row in reader:
            batch.append(row)
            if len(batch) >= chunk_size:
                yield batch
                batch = []
        if batch:
            yield batch


def aggregate_csv_naive(path: Path, group_col: str, value_col: str) -> dict[str, dict[str, float]]:
    """Naive approach loading the full CSV list into memory first."""
    with path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    totals: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        try:
            val = float(row[value_col])
        except (KeyError, TypeError, ValueError):
            continue
        key = row.get(group_col, "unknown") or "unknown"
        totals[key] += val
        counts[key] += 1

    return {
        k: {"count": counts[k], "total": round(totals[k], 2), "avg": round(totals[k] / counts[k], 2)}
        for k in sorted(counts)
    }


def aggregate_csv_streaming(
    path: Path,
    group_col: str,
    value_col: str,
    chunk_size: int = 1_000,
) -> dict[str, object]:
    """Constant-RAM chunked CSV aggregation tracking invalid rows safely."""
    totals: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    invalid_rows = 0
    chunks_seen = 0

    for chunk in iter_csv_chunks(path, chunk_size=chunk_size):
        chunks_seen += 1
        for row in chunk:
            try:
                val = float(row[value_col])
            except (KeyError, TypeError, ValueError):
                invalid_rows += 1
                continue
            key = row.get(group_col, "unknown") or "unknown"
            totals[key] += val
            counts[key] += 1

    groups = {
        k: {"count": counts[k], "total": round(totals[k], 2), "avg": round(totals[k] / counts[k], 2)}
        for k in sorted(counts)
    }
    return {"groups": groups, "invalid_rows": invalid_rows, "chunks_seen": chunks_seen}


def run_benchmark(n_rows: int = 50_000, chunk_size: int = 1_000) -> dict[str, float]:
    """Measure runtime and peak tracemalloc KB for naive load vs chunked stream."""
    rng = random.Random(21)
    categories = ["electronics", "books", "fashion", "grocery", "home"]
    with tempfile.NamedTemporaryFile("w", suffix=".csv", encoding="utf-8", newline="", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        writer = csv.writer(tmp)
        writer.writerow(["order_id", "category", "region", "amount"])
        for idx in range(n_rows):
            writer.writerow([f"ORD-{idx}", rng.choice(categories), f"R{idx % 5}", round(rng.uniform(50.0, 2500.0), 2)])

    try:
        tracemalloc.start()
        t0 = time.perf_counter()
        res_naive = aggregate_csv_naive(tmp_path, "category", "amount")
        naive_ms = (time.perf_counter() - t0) * 1000.0
        _, naive_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        tracemalloc.start()
        t0 = time.perf_counter()
        res_stream = aggregate_csv_streaming(tmp_path, "category", "amount", chunk_size=chunk_size)
        stream_ms = (time.perf_counter() - t0) * 1000.0
        _, stream_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        if res_naive != res_stream["groups"]:
            raise AssertionError("Streaming aggregation mismatch against naive reference")

        return {
            "n_rows": float(n_rows),
            "chunk_size": float(chunk_size),
            "naive_ms": round(naive_ms, 2),
            "stream_ms": round(stream_ms, 2),
            "naive_peak_kb": round(naive_peak / 1024.0, 1),
            "stream_peak_kb": round(stream_peak / 1024.0, 1),
            "ram_reduction_x": round(naive_peak / max(stream_peak, 1), 1),
        }
    finally:
        tmp_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Chunked CSV streaming benchmark")
    parser.add_argument("--rows", type=int, default=50_000)
    args = parser.parse_args()
    print(json.dumps(run_benchmark(args.rows), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
