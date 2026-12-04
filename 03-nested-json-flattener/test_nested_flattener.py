import importlib.util
from pathlib import Path
import sys
import pytest

_MOD_PATH = Path(__file__).with_name("nested_flattener.py")
_SPEC = importlib.util.spec_from_file_location("nested_flattener", _MOD_PATH)
assert _SPEC and _SPEC.loader
nf = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(nf)


SAMPLE_ORDER = {
    "order_id": "ORD-901",
    "customer": {"id": 42, "address": {"city": "Delhi", "pin": 110001}},
    "tags": ["express", "prepaid"],
    "items": [
        {"sku": "LAP-01", "qty": 1, "price": 54000},
        {"sku": "MOU-02", "qty": 2, "price": 999},
    ],
    "empty_meta": {},
    "empty_notes": [],
}


def test_recursive_and_iterative_produce_identical_flat_dict():
    rec = nf.flatten_recursive(SAMPLE_ORDER)
    itr = nf.flatten_iterative(SAMPLE_ORDER)
    naive = nf.flatten_naive_copy(SAMPLE_ORDER)
    assert rec == itr == naive
    assert rec["customer.address.city"] == "Delhi"
    assert rec["tags.0"] == "express"
    assert rec["items.1.sku"] == "MOU-02"
    assert rec["empty_meta"] == {}
    assert rec["empty_notes"] == []


def test_custom_separator_and_exclude_empty():
    flat = nf.flatten_iterative(SAMPLE_ORDER, sep="__", include_empty=False)
    assert flat["customer__address__pin"] == 110001
    assert "empty_meta" not in flat
    assert "empty_notes" not in flat


def test_json_list_mode_preserves_array_leaves():
    flat = nf.flatten_iterative(SAMPLE_ORDER, list_mode="json")
    assert flat["tags"] == '["express", "prepaid"]'
    assert flat["customer.id"] == 42


def test_invalid_list_mode_raises():
    with pytest.raises(ValueError, match="Unsupported list_mode"):
        nf.flatten_iterative(SAMPLE_ORDER, list_mode="xml")


def test_explode_and_flatten_normalizes_line_items():
    rows = nf.explode_and_flatten(SAMPLE_ORDER, explode_path="items")
    assert len(rows) == 2
    assert rows[0]["order_id"] == "ORD-901"
    assert rows[0]["items.sku"] == "LAP-01"
    assert rows[1]["items.sku"] == "MOU-02"
    assert rows[1]["customer.address.city"] == "Delhi"


def test_explode_on_empty_list_preserves_parent_row():
    order_no_items = {"order_id": "ORD-EMPTY", "customer": {"city": "Pune"}, "items": []}
    rows = nf.explode_and_flatten(order_no_items, explode_path="items")
    assert rows == [{"order_id": "ORD-EMPTY", "customer.city": "Pune"}]


def test_iterative_survives_past_python_recursion_limit():
    depth = sys.getrecursionlimit() + 200
    nested: dict[str, object] = {"leaf": 99}
    for i in range(depth):
        nested = {f"lvl{i}": nested}

    with pytest.raises(RecursionError):
        nf.flatten_recursive(nested, max_depth=depth + 10)

    out = nf.flatten_iterative(nested)
    assert list(out.values()) == [99]
    assert len(next(iter(out.keys())).split(".")) == depth + 1


def test_max_depth_guard_enforced_in_both_modes():
    nested = {"a": {"b": {"c": 1}}}
    with pytest.raises(ValueError, match="Max nesting depth"):
        nf.flatten_recursive(nested, max_depth=2)
    with pytest.raises(ValueError, match="Max nesting depth"):
        nf.flatten_iterative(nested, max_depth=2)


def test_circular_reference_raises_clean_value_error():
    cyclic: dict[str, object] = {"name": "loop"}
    cyclic["self"] = cyclic
    with pytest.raises(ValueError, match="Circular reference"):
        nf.flatten_recursive(cyclic)
    with pytest.raises(ValueError, match="Circular reference"):
        nf.flatten_iterative(cyclic)


def test_circular_list_raises_clean_value_error():
    arr: list[object] = []
    arr.append(arr)
    with pytest.raises(ValueError, match="Circular reference"):
        nf.flatten_iterative({"bad": arr})


def test_normalize_api_payloads_aligns_drifting_schemas(tmp_path: Path):
    records = [
        {"id": 1, "user": {"name": "Aarav"}},
        {"id": 2, "user": {"name": "Neha", "tier": "pro"}, "extra": True},
    ]
    cols, aligned = nf.normalize_api_payloads(records)
    assert cols == ["id", "user.name", "user.tier", "extra"]
    assert aligned[0] == {"id": 1, "user.name": "Aarav", "user.tier": None, "extra": None}
    assert aligned[1]["extra"] is True

    csv_file = tmp_path / "normalized.csv"
    count = nf.write_normalized_csv(records, csv_file)
    assert count == 2
    assert "user.tier" in csv_file.read_text(encoding="utf-8").splitlines()[0]


def test_benchmark_outputs_verified_metrics():
    stats = nf.run_benchmark(n_records=300, deep_chain=sys.getrecursionlimit() + 100)
    assert stats["n_records"] == 300
    assert stats["columns_per_row"] == 14
    assert stats["recursive_hit_limit"] is True
    assert stats["recursive_dfs_ms"] > 0
    assert stats["iterative_deep_ms"] > 0
