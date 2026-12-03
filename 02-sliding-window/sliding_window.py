"""Sliding window rolling metrics (fixed and variable windows) with benchmark.

Compares O(n * k) slice recomputation against O(n) incremental sliding window
for fixed-size rolling averages, plus an O(n) variable-size two-pointer window.
"""

from __future__ import annotations

from collections.abc import Sequence
import random
import time


def rolling_mean_naive(values: Sequence[float], window: int) -> list[float]:
    """O(n * k) rolling mean that re-sums each slice from scratch."""
    if window <= 0:
        raise ValueError("window must be positive")
    if window > len(values):
        return []
    return [
        sum(values[i - window + 1 : i + 1]) / window
        for i in range(window - 1, len(values))
    ]


def rolling_mean_sliding(values: Sequence[float], window: int) -> list[float]:
    """O(n) rolling mean using a running sum (add entering, drop leaving)."""
    if window <= 0:
        raise ValueError("window must be positive")
    if window > len(values):
        return []

    running_sum = float(sum(values[:window]))
    means = [running_sum / window]

    for i in range(window, len(values)):
        running_sum += values[i] - values[i - window]
        means.append(running_sum / window)

    return means


def longest_subarray_within_budget(values: Sequence[float], max_sum: float) -> tuple[int, int, float]:
    """Variable-size O(n) sliding window for non-negative values.

    Returns (start_index, length, window_sum) of the longest contiguous window
    whose sum is <= max_sum. Returns (-1, 0, 0.0) if no element fits.
    """
    if max_sum < 0:
        raise ValueError("max_sum must be non-negative")

    left = 0
    current_sum = 0.0
    best_start = -1
    best_len = 0
    best_sum = 0.0

    for right, val in enumerate(values):
        if val < 0:
            raise ValueError("values must be non-negative for variable-window budget")
        current_sum += val
        while current_sum > max_sum and left <= right:
            current_sum -= values[left]
            left += 1

        cur_len = right - left + 1
        if cur_len > best_len:
            best_len = cur_len
            best_start = left
            best_sum = current_sum

    return (best_start, best_len, round(best_sum, 6))


def run_benchmark(
    n_points: int = 50_000,
    window: int = 500,
    seed: int = 7,
) -> dict[str, float]:
    """Measure wall-clock milliseconds for naive vs incremental sliding window."""
    rng = random.Random(seed)
    series = [rng.uniform(10.0, 200.0) for _ in range(n_points)]

    t0 = time.perf_counter()
    naive_res = rolling_mean_naive(series, window)
    naive_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    sliding_res = rolling_mean_sliding(series, window)
    sliding_ms = (time.perf_counter() - t0) * 1000.0

    max_diff = max(abs(a - b) for a, b in zip(naive_res, sliding_res))
    if max_diff > 1e-8:
        raise AssertionError(f"Numerical drift too large: {max_diff}")

    return {
        "n_points": float(n_points),
        "window": float(window),
        "naive_ms": round(naive_ms, 2),
        "sliding_ms": round(sliding_ms, 2),
        "speedup": round(naive_ms / sliding_ms, 1) if sliding_ms > 0 else 0.0,
        "max_diff": max_diff,
    }


if __name__ == "__main__":
    stats = run_benchmark()
    print(f"Series: {int(stats['n_points']):,} points, window={int(stats['window'])}")
    print(f"Naive slice sum O(n*k): {stats['naive_ms']:.2f} ms")
    print(f"Sliding window  O(n)  : {stats['sliding_ms']:.2f} ms ({stats['speedup']:.1f}x faster)")
    print(f"Max float diff        : {stats['max_diff']:.2e}")
