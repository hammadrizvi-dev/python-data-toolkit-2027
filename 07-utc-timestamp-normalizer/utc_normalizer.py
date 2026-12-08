"""ISO-8601 UTC timestamp normalizer across mixed strings, offsets, and Unix epochs."""

from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
import json
import math
from pathlib import Path
import time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


_FALLBACK_OFFSETS = {
    "UTC": timezone.utc,
    "GMT": timezone.utc,
    "Asia/Kolkata": timezone(timedelta(hours=5, minutes=30), name="IST"),
    "Asia/Calcutta": timezone(timedelta(hours=5, minutes=30), name="IST"),
    "Asia/Dubai": timezone(timedelta(hours=4), name="GST"),
    "Asia/Singapore": timezone(timedelta(hours=8), name="SGT"),
}


@lru_cache(maxsize=32)
def _resolve_tz(tz_name: str):
    """Use stdlib ZoneInfo when OS/tzdata is installed, falling back on Windows."""
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        if tz_name in _FALLBACK_OFFSETS:
            return _FALLBACK_OFFSETS[tz_name]
        raise


_COMMON_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d-%m-%Y %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
)


_EPOCH_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)


def to_utc_iso(raw_value: str | int | float, default_tz: str = "Asia/Kolkata") -> str:
    """Normalize ISO strings, common slash/dash formats, or epoch sec/ms to UTC ISO-8601."""
    if raw_value is None or isinstance(raw_value, bool):
        raise ValueError("None or boolean is not a valid timestamp")

    if isinstance(raw_value, (int, float)):
        ts = float(raw_value)
        if not math.isfinite(ts):
            raise ValueError("Non-finite numeric timestamp")
        if abs(ts) >= 1e11:  # Milliseconds heuristic (>= year 1973 ms)
            ts /= 1000.0
        try:
            dt = _EPOCH_UTC + timedelta(seconds=ts)
        except OverflowError as exc:
            raise ValueError(f"Timestamp out of range: {raw_value!r}") from exc
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    text = str(raw_value).strip()
    if not text:
        raise ValueError("Empty timestamp string")

    try:
        if text.lstrip("-").isdigit():
            return to_utc_iso(int(text), default_tz=default_tz)
        if "." in text and text.lstrip("-").replace(".", "", 1).isdigit():
            return to_utc_iso(float(text), default_tz=default_tz)
    except ValueError as exc:
        raise ValueError(f"Unrecognized numeric timestamp: {raw_value!r}") from exc

    normalized_iso = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
    try:
        parsed = datetime.fromisoformat(normalized_iso)
        if isinstance(parsed, date) and not isinstance(parsed, datetime):
            dt = datetime(parsed.year, parsed.month, parsed.day)
        else:
            dt = parsed
    except ValueError:
        dt = None
        for fmt in _COMMON_FORMATS:
            try:
                dt = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
        if dt is None:
            raise ValueError(f"Unrecognized timestamp format: {raw_value!r}") from None

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_resolve_tz(default_tz))
    utc_dt = dt.astimezone(timezone.utc)
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_timestamp_batch(
    values: list[str | int | float],
    default_tz: str = "Asia/Kolkata",
) -> dict[str, object]:
    """Normalize a mixed list safely without aborting on malformed rows."""
    converted: list[str | None] = []
    errors = 0
    for val in values:
        try:
            converted.append(to_utc_iso(val, default_tz=default_tz))
        except ValueError:
            converted.append(None)
            errors += 1
    return {
        "total": len(values),
        "normalized": len(values) - errors,
        "errors": errors,
        "results": converted,
    }


def run_benchmark(n_items: int = 20_000) -> dict[str, float]:
    """Compare cached default ZoneInfo normalization speed across mixed inputs."""
    samples: list[str | int] = []
    for i in range(n_items):
        mod = i % 4
        if mod == 0:
            samples.append("2026-12-09T09:30:00+05:30")
        elif mod == 1:
            samples.append("2026-12-09T04:00:00Z")
        elif mod == 2:
            samples.append(1796788800 + (i % 60))
        else:
            samples.append("09/12/2026 09:30:00")

    tz_cache = _resolve_tz("Asia/Kolkata")
    t0 = time.perf_counter()
    for val in samples:
        if isinstance(val, int):
            datetime.fromtimestamp(val, tz=timezone.utc)
        elif val.endswith("Z"):
            datetime.fromisoformat(val[:-1] + "+00:00")
        elif "T" in val:
            datetime.fromisoformat(val).astimezone(timezone.utc)
        else:
            datetime.strptime(val, "%d/%m/%Y %H:%M:%S").replace(tzinfo=tz_cache).astimezone(timezone.utc)
    fast_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    out = normalize_timestamp_batch(samples)
    batch_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "n_items": float(n_items),
        "fast_path_ms": round(fast_ms, 2),
        "batch_normalizer_ms": round(batch_ms, 2),
        "normalized_count": float(int(out["normalized"])),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ISO-8601 UTC timestamp normalizer CLI and benchmark")
    parser.add_argument("--value", help="Single timestamp string or epoch to normalize")
    parser.add_argument("--file", type=Path, help="Text file with one timestamp per line")
    parser.add_argument("--tz", default="Asia/Kolkata", help="Default timezone for naive timestamps")
    parser.add_argument("--benchmark", action="store_true", help="Run batch speed benchmark")
    parser.add_argument("--items", type=int, default=20_000, help="Benchmark item count")
    args = parser.parse_args(argv)

    if args.value is not None:
        print(to_utc_iso(args.value, default_tz=args.tz))
        return 0

    if args.file is not None:
        lines = [line.strip() for line in args.file.read_text(encoding="utf-8").splitlines() if line.strip()]
        print(json.dumps(normalize_timestamp_batch(lines, default_tz=args.tz), indent=2))
        return 0

    print(json.dumps(run_benchmark(args.items), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
