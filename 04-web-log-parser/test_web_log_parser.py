import pytest

from web_log_parser import (
    parse_line_compiled,
    parse_line_split,
    parse_line_uncompiled,
    percentile,
    summarize_logs,
)


SAMPLE_LINES = [
    '192.168.1.10 - - [06/Dec/2026:09:00:01 +0530] "GET /api/orders HTTP/1.1" 200 1420 18.5',
    '192.168.1.11 - - [06/Dec/2026:09:00:02 +0530] "POST /api/login HTTP/1.1" 401 - 42.0',
    '192.168.1.12 - - [06/Dec/2026:09:00:03 +0530] "GET /api/orders HTTP/1.1" 500 512 110.0',
    '192.168.1.13 - - [06/Dec/2026:09:00:04 +0530] "GET /health HTTP/1.1" 200 64',
    "THIS IS CORRUPTED LOG TEXT",
    "",
]


def test_parsers_agree_on_valid_and_dash_bytes():
    for line in SAMPLE_LINES[:4]:
        c = parse_line_compiled(line)
        u = parse_line_uncompiled(line)
        s = parse_line_split(line)
        assert c is not None
        assert c == u == s


def test_dash_bytes_and_optional_latency():
    rec = parse_line_compiled(SAMPLE_LINES[1])
    assert rec is not None
    assert rec.bytes_sent == 0
    assert rec.latency_ms == 42.0

    no_lat = parse_line_compiled(SAMPLE_LINES[3])
    assert no_lat is not None
    assert no_lat.latency_ms is None


def test_malformed_line_returns_none():
    assert parse_line_compiled("bad line") is None
    assert parse_line_split("bad line") is None


def test_summarize_logs_counts_and_percentiles():
    report = summarize_logs(SAMPLE_LINES)
    assert report["total_lines"] == 5
    assert report["valid_lines"] == 4
    assert report["invalid_lines"] == 1
    assert report["error_rate_pct"] == 50.0
    assert report["status_buckets"] == {"2xx": 2, "4xx": 1, "5xx": 1}
    assert report["top_paths"][0] == ("/api/orders", 2)
    assert report["latency"]["p50_ms"] == 42.0
    assert report["latency"]["p95_ms"] > 90.0


def test_percentile_validation():
    assert percentile([10.0], 95.0) == 10.0
    with pytest.raises(ValueError):
        percentile([], 50.0)
    with pytest.raises(ValueError):
        percentile([1.0, 2.0], 120.0)
