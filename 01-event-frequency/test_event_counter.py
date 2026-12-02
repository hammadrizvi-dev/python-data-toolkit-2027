import importlib.util
from pathlib import Path
import pytest

_MOD_PATH = Path(__file__).with_name("event_counter.py")
_SPEC = importlib.util.spec_from_file_location("event_counter", _MOD_PATH)
assert _SPEC and _SPEC.loader
event_counter = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(event_counter)


def test_all_implementations_match_on_sample_events():
    events = ["click", "view", "click", "purchase", "view", "click"]
    expected = {"click": 3, "view": 2, "purchase": 1}

    assert event_counter.count_events_list_scan(events) == expected
    assert event_counter.count_events_hashmap(events) == expected
    assert event_counter.count_events_counter(events) == expected


def test_empty_input_returns_empty_dict():
    assert event_counter.count_events_list_scan([]) == {}
    assert event_counter.count_events_hashmap([]) == {}
    assert event_counter.count_events_counter([]) == {}


def test_top_k_breaks_ties_alphabetically():
    events = ["beta", "alpha", "gamma", "beta", "alpha", "delta"]
    assert event_counter.top_k_events(events, k=3) == [("alpha", 2), ("beta", 2), ("delta", 1)]


def test_top_k_zero_and_negative_k():
    assert event_counter.top_k_events(["a", "b"], k=0) == []
    with pytest.raises(ValueError, match="non-negative"):
        event_counter.top_k_events(["a", "b"], k=-1)


def test_benchmark_returns_consistent_positive_timings():
    stats = event_counter.run_benchmark(n_events=1_000, n_unique=50, seed=1)
    assert stats["list_ms"] > 0
    assert stats["dict_ms"] > 0
    assert stats["counter_ms"] > 0
    assert stats["list_ms"] > stats["counter_ms"]
