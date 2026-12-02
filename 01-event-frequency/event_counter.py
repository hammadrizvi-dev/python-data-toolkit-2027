"""Event frequency counter and benchmark comparing list scan, dict.get(), and Counter.

Compares three ways to aggregate event counts in pure Python stdlib:
  1. Nested list scan       -> O(n * k)
  2. Plain dict.get() loop  -> O(n)
  3. collections.Counter    -> C-level O(n)
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
import random
import time


def count_events_list_scan(events: Iterable[str]) -> dict[str, int]:
    """Baseline O(n * k) linear scan using a list of [key, count] pairs."""
    seen: list[list[object]] = []
    for event in events:
        for pair in seen:
            if pair[0] == event:
                pair[1] = int(pair[1]) + 1
                break
        else:
            seen.append([event, 1])
    return {str(k): int(v) for k, v in seen}


def count_events_hashmap(events: Iterable[str]) -> dict[str, int]:
    """O(n) frequency count using a Python dict hash table."""
    counts: dict[str, int] = {}
    for event in events:
        counts[event] = counts.get(event, 0) + 1
    return counts


def count_events_counter(events: Iterable[str]) -> dict[str, int]:
    """O(n) frequency count using C-accelerated collections.Counter."""
    return dict(Counter(events))


def top_k_events(events: Iterable[str], k: int = 5) -> list[tuple[str, int]]:
    """Return top-k (event, count) pairs sorted by count desc, then event name asc."""
    if k < 0:
        raise ValueError("k must be non-negative")
    if k == 0:
        return []
    counts = Counter(events)
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return ranked[:k]


def run_benchmark(
    n_events: int = 30_000,
    n_unique: int = 400,
    seed: int = 7,
) -> dict[str, float]:
    """Measure wall-clock milliseconds for all three aggregation approaches."""
    rng = random.Random(seed)
    keys = [f"evt_{i}" for i in range(n_unique)]
    events = [rng.choice(keys) for _ in range(n_events)]

    t0 = time.perf_counter()
    res_list = count_events_list_scan(events)
    list_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    res_dict = count_events_hashmap(events)
    dict_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    res_counter = count_events_counter(events)
    counter_ms = (time.perf_counter() - t0) * 1000.0

    if not (res_list == res_dict == res_counter):
        raise AssertionError("Mismatch between aggregation implementations")

    return {
        "n_events": float(n_events),
        "n_unique": float(n_unique),
        "list_ms": round(list_ms, 2),
        "dict_ms": round(dict_ms, 2),
        "counter_ms": round(counter_ms, 2),
        "speedup_vs_list": round(list_ms / counter_ms, 1) if counter_ms > 0 else 0.0,
    }


if __name__ == "__main__":
    stats = run_benchmark()
    print(f"Events: {int(stats['n_events']):,} ({int(stats['n_unique'])} unique keys)")
    print(f"Nested list scan O(n*k): {stats['list_ms']:.2f} ms")
    print(f"dict.get() loop  O(n)  : {stats['dict_ms']:.2f} ms")
    print(f"Counter() C-map  O(n)  : {stats['counter_ms']:.2f} ms ({stats['speedup_vs_list']:.1f}x faster)")
