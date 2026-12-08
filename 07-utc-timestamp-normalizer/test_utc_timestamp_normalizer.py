from zoneinfo import ZoneInfoNotFoundError

import pytest

from utc_normalizer import main, normalize_timestamp_batch, run_benchmark, to_utc_iso


def test_ist_and_naive_formats_to_utc_conversion():
    assert to_utc_iso("2026-12-09T09:30:00+05:30") == "2026-12-09T04:00:00Z"
    assert to_utc_iso("09/12/2026 09:30:00", default_tz="Asia/Kolkata") == "2026-12-09T04:00:00Z"
    assert to_utc_iso("09-12-2026 09:30:00", default_tz="Asia/Kolkata") == "2026-12-09T04:00:00Z"
    assert to_utc_iso("2026-12-09 04:00:00", default_tz="UTC") == "2026-12-09T04:00:00Z"
    assert to_utc_iso("2026-12-09", default_tz="Asia/Kolkata") == "2026-12-08T18:30:00Z"


def test_epoch_seconds_milliseconds_fractional_and_negative():
    # 2026-12-09T04:00:00Z in epoch seconds
    assert to_utc_iso(1796788800) == "2026-12-09T04:00:00Z"
    assert to_utc_iso(1796788800000) == "2026-12-09T04:00:00Z"
    assert to_utc_iso("1796788800") == "2026-12-09T04:00:00Z"
    assert to_utc_iso("1796788800.75") == "2026-12-09T04:00:00Z"
    assert to_utc_iso(-86400) == "1969-12-31T00:00:00Z"


def test_z_suffix_and_invalid_values():
    assert to_utc_iso("2026-12-09T04:00:00Z") == "2026-12-09T04:00:00Z"
    assert to_utc_iso("2026-12-09T04:00:00z") == "2026-12-09T04:00:00Z"
    for bad in ("not-a-date", "", "   ", True, None, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            to_utc_iso(bad)  # type: ignore[arg-type]


def test_unknown_timezone_raises():
    with pytest.raises(ZoneInfoNotFoundError):
        to_utc_iso("2026-12-09 09:30:00", default_tz="Mars/Olympus")


def test_batch_handles_mixed_empty_and_broken_inputs():
    empty_out = normalize_timestamp_batch([])
    assert empty_out == {"total": 0, "normalized": 0, "errors": 0, "results": []}

    out = normalize_timestamp_batch(
        ["2026-12-09T04:00:00Z", "09/12/2026 14:15", "bad-timestamp", 1796788800, None]  # type: ignore[list-item]
    )
    assert out["total"] == 5
    assert out["normalized"] == 3
    assert out["errors"] == 2
    assert out["results"] == [
        "2026-12-09T04:00:00Z",
        "2026-12-09T08:45:00Z",
        None,
        "2026-12-09T04:00:00Z",
        None,
    ]


def test_cli_value_file_and_benchmark(tmp_path, capsys):
    assert main(["--value", "2026-12-09T09:30:00+05:30"]) == 0
    assert capsys.readouterr().out.strip() == "2026-12-09T04:00:00Z"

    sample_file = tmp_path / "dates.txt"
    sample_file.write_text("2026-12-09T04:00:00Z\nbad\n1796788800\n", encoding="utf-8")
    assert main(["--file", str(sample_file)]) == 0
    assert '"normalized": 2' in capsys.readouterr().out

    bench = run_benchmark(n_items=400)
    assert bench["normalized_count"] == 400.0
    assert bench["fast_path_ms"] > 0.0
    assert bench["batch_normalizer_ms"] > 0.0
