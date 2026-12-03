import importlib.util
from pathlib import Path
import pytest

_MOD_PATH = Path(__file__).with_name("sliding_window.py")
_SPEC = importlib.util.spec_from_file_location("sliding_window", _MOD_PATH)
assert _SPEC and _SPEC.loader
sw = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(sw)


def test_fixed_window_matches_naive():
    values = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0]
    naive = sw.rolling_mean_naive(values, window=3)
    sliding = sw.rolling_mean_sliding(values, window=3)
    assert naive == pytest.approx([20.0, 30.0, 40.0, 50.0])
    assert sliding == pytest.approx(naive)


def test_window_larger_than_series_returns_empty():
    assert sw.rolling_mean_naive([1.0, 2.0], window=5) == []
    assert sw.rolling_mean_sliding([1.0, 2.0], window=5) == []


def test_non_positive_window_raises():
    with pytest.raises(ValueError, match="positive"):
        sw.rolling_mean_sliding([1.0, 2.0, 3.0], window=0)


def test_variable_window_longest_within_budget():
    latencies = [4.0, 2.0, 1.0, 1.0, 5.0, 1.0, 1.0, 1.0]
    start, length, total = sw.longest_subarray_within_budget(latencies, max_sum=5.0)
    assert (start, length, total) == (1, 3, 4.0)


def test_variable_window_rejects_negative_values():
    with pytest.raises(ValueError, match="non-negative"):
        sw.longest_subarray_within_budget([1.0, -2.0, 3.0], max_sum=5.0)


def test_benchmark_runs_and_sliding_is_faster():
    stats = sw.run_benchmark(n_points=5_000, window=100, seed=3)
    assert stats["naive_ms"] > stats["sliding_ms"]
    assert stats["max_diff"] < 1e-8
