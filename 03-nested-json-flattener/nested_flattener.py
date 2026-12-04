"""Recursive and iterative nested JSON flattener + API record normalizer.

Built with Python standard library only. Handles deeply nested REST/webhook API
payloads, heterogeneous arrays (index, explode, json modes), circular reference
checks, schema-aligned tabular normalization, and performance benchmarks.
"""

from __future__ import annotations

import argparse
from collections import deque
import csv
from collections.abc import Mapping, Sequence
import json
from pathlib import Path
import random
import sys
import time
from typing import Any


Scalar = str | int | float | bool | None
LIST_MODES = ("index", "json")


def _validate_mode(list_mode: str) -> None:
    if list_mode not in LIST_MODES:
        raise ValueError(f"Unsupported list_mode {list_mode!r}; expected one of {LIST_MODES}")


def flatten_naive_copy(
    data: Mapping[str, Any],
    sep: str = ".",
    max_depth: int = 64,
) -> dict[str, Any]:
    """Naive recursive flattening that allocates intermediate dicts per level.

    Useful as a baseline to compare against single-accumulator DFS and iterative
    stack traversal on realistic nested API batches.
    """
    if max_depth <= 0:
        raise ValueError("max_depth must be positive")

    def _walk(node: Any, depth: int) -> dict[str, Any]:
        if depth > max_depth:
            raise ValueError(f"Max nesting depth ({max_depth}) exceeded")
        if isinstance(node, Mapping):
            if not node:
                return {"": {}}
            out: dict[str, Any] = {}
            for key, value in node.items():
                key_str = str(key)
                if isinstance(value, (Mapping, list, tuple)):
                    sub = _walk(value, depth + 1)
                    if sub == {"": {}}:
                        out[key_str] = {}
                    elif sub == {"": []}:
                        out[key_str] = []
                    else:
                        for sub_k, sub_v in sub.items():
                            out[f"{key_str}{sep}{sub_k}"] = sub_v
                else:
                    out[key_str] = value
            return out
        if isinstance(node, (list, tuple)):
            if not node:
                return {"": []}
            out = {}
            for idx, item in enumerate(node):
                if isinstance(item, (Mapping, list, tuple)):
                    sub = _walk(item, depth + 1)
                    if sub == {"": {}}:
                        out[str(idx)] = {}
                    elif sub == {"": []}:
                        out[str(idx)] = []
                    else:
                        for sub_k, sub_v in sub.items():
                            out[f"{idx}{sep}{sub_k}"] = sub_v
                else:
                    out[str(idx)] = item
            return out
        return {"": node}

    if not data:
        return {}
    return _walk(data, 0)


def flatten_recursive(
    data: Mapping[str, Any],
    sep: str = ".",
    list_mode: str = "index",
    max_depth: int = 64,
    include_empty: bool = True,
) -> dict[str, Any]:
    """Flatten nested dicts/lists in a single pass writing into one accumulator."""
    _validate_mode(list_mode)
    if max_depth <= 0:
        raise ValueError("max_depth must be positive")

    result: dict[str, Any] = {}
    active_ids: set[int] = set()

    def _visit(node: Any, prefix: str, depth: int) -> None:
        if depth > max_depth:
            raise ValueError(f"Max nesting depth ({max_depth}) exceeded")

        if isinstance(node, Mapping):
            obj_id = id(node)
            if obj_id in active_ids:
                raise ValueError(f"Circular reference detected at {prefix or '<root>'}")
            if not node:
                if include_empty and prefix:
                    result[prefix] = {}
                return
            active_ids.add(obj_id)
            try:
                for key, val in node.items():
                    next_key = f"{prefix}{sep}{key}" if prefix else str(key)
                    _visit(val, next_key, depth + 1)
            finally:
                active_ids.remove(obj_id)
            return

        if isinstance(node, (list, tuple)):
            obj_id = id(node)
            if obj_id in active_ids:
                raise ValueError(f"Circular reference detected at {prefix or '<root>'}")
            if list_mode == "json":
                result[prefix] = json.dumps(node, ensure_ascii=False)
                return
            if not node:
                if include_empty and prefix:
                    result[prefix] = []
                return
            active_ids.add(obj_id)
            try:
                for idx, item in enumerate(node):
                    next_key = f"{prefix}{sep}{idx}" if prefix else str(idx)
                    _visit(item, next_key, depth + 1)
            finally:
                active_ids.remove(obj_id)
            return

        result[prefix] = node

    _visit(data, "", 0)
    return result


_EXIT_NODE = object()


def flatten_iterative(
    data: Mapping[str, Any],
    sep: str = ".",
    list_mode: str = "index",
    max_depth: int | None = None,
    include_empty: bool = True,
) -> dict[str, Any]:
    """Stack-based flattener safe past Python's recursion limit (depth > 1,000)."""
    _validate_mode(list_mode)
    if max_depth is not None and max_depth <= 0:
        raise ValueError("max_depth must be positive")

    result: dict[str, Any] = {}
    active_ids: set[int] = set()
    stack: deque[tuple[Any, str, int]] = deque([(data, "", 0)])

    while stack:
        node, prefix, depth = stack.pop()
        if node is _EXIT_NODE:
            active_ids.discard(depth)
            continue
        if max_depth is not None and depth > max_depth:
            raise ValueError(f"Max nesting depth ({max_depth}) exceeded")

        if isinstance(node, Mapping):
            obj_id = id(node)
            if obj_id in active_ids:
                raise ValueError(f"Circular reference detected at {prefix or '<root>'}")
            if not node:
                if include_empty and prefix:
                    result[prefix] = {}
                continue
            active_ids.add(obj_id)
            stack.append((_EXIT_NODE, "", obj_id))
            for key, val in reversed(list(node.items())):
                next_key = f"{prefix}{sep}{key}" if prefix else str(key)
                stack.append((val, next_key, depth + 1))
        elif isinstance(node, (list, tuple)):
            obj_id = id(node)
            if obj_id in active_ids:
                raise ValueError(f"Circular reference detected at {prefix or '<root>'}")
            if list_mode == "json":
                result[prefix] = json.dumps(node, ensure_ascii=False)
                continue
            if not node:
                if include_empty and prefix:
                    result[prefix] = []
                continue
            active_ids.add(obj_id)
            stack.append((_EXIT_NODE, "", obj_id))
            for idx in range(len(node) - 1, -1, -1):
                next_key = f"{prefix}{sep}{idx}" if prefix else str(idx)
                stack.append((node[idx], next_key, depth + 1))
        else:
            result[prefix] = node

    return result


def explode_and_flatten(
    record: Mapping[str, Any],
    explode_path: str,
    sep: str = ".",
) -> list[dict[str, Any]]:
    """Explode a nested list field (e.g. 'items') into normalized tabular rows.

    When the target list is empty or missing, preserves one row with parent fields
    so parent records are never dropped silently in ETL jobs.
    """
    parts = explode_path.split(sep)
    cur: Any = record
    for p in parts:
        if isinstance(cur, Mapping) and p in cur:
            cur = cur[p]
        else:
            cur = None
            break

    base = _omit_path(record, parts)
    base_flat = flatten_recursive(base, sep=sep)

    if not isinstance(cur, list) or not cur:
        return [base_flat]

    rows: list[dict[str, Any]] = []
    for elem in cur:
        row = dict(base_flat)
        if isinstance(elem, Mapping):
            sub = flatten_recursive({parts[-1]: elem}, sep=sep)
            row.update(sub)
        else:
            row[explode_path] = elem
        rows.append(row)
    return rows


def _omit_path(node: Mapping[str, Any], parts: list[str]) -> dict[str, Any]:
    out = dict(node)
    head = parts[0]
    if head not in out:
        return out
    if len(parts) == 1:
        out.pop(head, None)
        return out
    if isinstance(out[head], Mapping):
        out[head] = _omit_path(out[head], parts[1:])
    return out


def normalize_api_payloads(
    records: Sequence[Mapping[str, Any]],
    sep: str = ".",
    list_mode: str = "index",
    explode_path: str | None = None,
    use_iterative: bool = True,
) -> tuple[list[str], list[dict[str, Any]]]:
    """Flatten a batch of heterogeneous API payloads and align uniform CSV/table columns."""
    flat_rows: list[dict[str, Any]] = []
    flatten_fn = flatten_iterative if use_iterative else flatten_recursive

    for rec in records:
        if explode_path:
            flat_rows.extend(explode_and_flatten(rec, explode_path=explode_path, sep=sep))
        else:
            flat_rows.append(flatten_fn(rec, sep=sep, list_mode=list_mode))

    columns: list[str] = []
    seen_cols: set[str] = set()
    for row in flat_rows:
        for col in row:
            if col not in seen_cols:
                seen_cols.add(col)
                columns.append(col)

    aligned = [{col: row.get(col) for col in columns} for row in flat_rows]
    return columns, aligned


def write_normalized_csv(
    records: Sequence[Mapping[str, Any]],
    out_csv: Path,
    sep: str = ".",
    explode_path: str | None = None,
) -> int:
    """Write normalized flattened records directly to a UTF-8 CSV file."""
    columns, aligned = normalize_api_payloads(records, sep=sep, explode_path=explode_path)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows(aligned)
    return len(aligned)


def generate_sample_api_batch(n_records: int = 4_000, seed: int = 42) -> list[dict[str, Any]]:
    """Build realistic nested e-commerce / webhook API JSON payloads for benchmarks."""
    rng = random.Random(seed)
    statuses = ("paid", "pending", "refunded")
    cities = ("Delhi", "Bengaluru", "Mumbai", "Pune", "Hyderabad")
    batch: list[dict[str, Any]] = []
    for idx in range(n_records):
        batch.append(
            {
                "event_id": f"evt_{idx:06d}",
                "meta": {
                    "source": "checkout_v3",
                    "trace": {"region": "ap-south-1", "attempt": (idx % 3) + 1},
                },
                "customer": {
                    "id": 10_000 + idx,
                    "tier": "pro" if idx % 4 == 0 else "free",
                    "geo": {"city": cities[idx % len(cities)], "pincode": 110001 + (idx % 90)},
                },
                "order": {
                    "status": statuses[idx % len(statuses)],
                    "amount": round(rng.uniform(199.0, 4999.0), 2),
                    "items": [
                        {"sku": f"SKU-{idx % 50}", "qty": 1 + (idx % 3)},
                        {"sku": f"SKU-{(idx + 7) % 50}", "qty": 1},
                    ],
                },
            }
        )
    return batch


def run_benchmark(n_records: int = 4_000, deep_chain: int = 1_200, seed: int = 42) -> dict[str, Any]:
    """Compare naive copy recursion, single-dict DFS, and iterative stack traversal."""
    batch = generate_sample_api_batch(n_records=n_records, seed=seed)

    t0 = time.perf_counter()
    res_naive = [flatten_naive_copy(item) for item in batch]
    naive_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    res_rec = [flatten_recursive(item) for item in batch]
    rec_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    res_iter = [flatten_iterative(item) for item in batch]
    iter_ms = (time.perf_counter() - t0) * 1000.0

    if res_naive != res_rec or res_rec != res_iter:
        raise AssertionError("Flattener implementations diverged in output")

    deep_obj: dict[str, Any] = {"leaf": "ok"}
    for level in range(deep_chain):
        deep_obj = {f"k{level}": deep_obj}

    rec_limit = sys.getrecursionlimit()
    rec_hit_limit = False
    try:
        flatten_recursive(deep_obj, max_depth=deep_chain + 50)
    except RecursionError:
        rec_hit_limit = True

    t0 = time.perf_counter()
    iter_deep = flatten_iterative(deep_obj)
    deep_ms = (time.perf_counter() - t0) * 1000.0
    assert list(iter_deep.values()) == ["ok"]

    return {
        "n_records": n_records,
        "columns_per_row": len(res_iter[0]),
        "naive_copy_ms": round(naive_ms, 2),
        "recursive_dfs_ms": round(rec_ms, 2),
        "iterative_stack_ms": round(iter_ms, 2),
        "speedup_dfs_vs_naive": round(naive_ms / max(rec_ms, 1e-6), 2),
        "deep_chain_depth": deep_chain + 1,
        "python_recursion_limit": rec_limit,
        "recursive_hit_limit": rec_hit_limit,
        "iterative_deep_ms": round(deep_ms, 2),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Flatten nested JSON API payloads into flat rows")
    parser.add_argument("--input", type=Path, help="Input .json file (dict or list of dicts)")
    parser.add_argument("--output-csv", type=Path, help="Optional CSV output path")
    parser.add_argument("--explode", type=str, default=None, help="Optional dotted list path to explode")
    parser.add_argument("--sep", type=str, default=".", help="Key separator")
    parser.add_argument("--benchmark", action="store_true", help="Run benchmark and print metrics")
    parser.add_argument("--records", type=int, default=4_000, help="Number of payloads in benchmark")
    args = parser.parse_args()

    if args.benchmark or not args.input:
        stats = run_benchmark(n_records=args.records)
        print(json.dumps(stats, indent=2))
        return 0

    raw = json.loads(args.input.read_text(encoding="utf-8"))
    records = raw if isinstance(raw, list) else [raw]
    if args.output_csv:
        written = write_normalized_csv(records, args.output_csv, sep=args.sep, explode_path=args.explode)
        print(f"Wrote {written} flattened rows to {args.output_csv}")
    else:
        _, rows = normalize_api_payloads(records, sep=args.sep, explode_path=args.explode)
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
