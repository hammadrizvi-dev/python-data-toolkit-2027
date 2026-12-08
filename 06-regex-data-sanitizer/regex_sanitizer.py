"""Regex sanitizer for messy emails, phone numbers, whitespace, and SKU IDs."""

from __future__ import annotations

import argparse
import json
import random
import re
import time
from typing import Iterable


_WHITESPACE_RE = re.compile(r"\s+")
_EMAIL_RE = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$")
_NON_DIGIT_RE = re.compile(r"\D+")
_SKU_CLEAN_RE = re.compile(r"[^A-Z0-9\-]+")
_MULTI_DASH_RE = re.compile(r"-{2,}")


def normalize_whitespace(text: str) -> str:
    """Collapse repeated whitespace and strip ends."""
    return _WHITESPACE_RE.sub(" ", text).strip()


def sanitize_email(raw_email: str) -> str | None:
    """Trim spaces, lowercase email, and return None when format is invalid."""
    cleaned = normalize_whitespace(raw_email).replace(" ", "").lower()
    if not _EMAIL_RE.match(cleaned):
        return None
    return cleaned


def mask_email(valid_email: str) -> str:
    """Mask email local-part for safe logs (e.g., h***d@example.com)."""
    local, domain = valid_email.split("@", 1)
    if len(local) <= 2:
        masked = local[0] + "***"
    else:
        masked = f"{local[0]}***{local[-1]}"
    return f"{masked}@{domain}"


def sanitize_phone(raw_phone: str, default_country: str = "+91") -> str | None:
    """Normalize phone formats (10 digits, 0-prefix, 91-prefix) to +<cc><10digits>."""
    digits = _NON_DIGIT_RE.sub("", raw_phone or "")
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    elif len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) != 10:
        return None
    if digits[0] not in {"6", "7", "8", "9"}:
        return None
    return f"{default_country}{digits}"


def sanitize_sku(raw_sku: str) -> str:
    """Uppercase SKU and replace spaces/underscores/symbols with single dashes."""
    upper = (raw_sku or "").strip().upper().replace("_", "-").replace(" ", "-")
    stripped = _SKU_CLEAN_RE.sub("-", upper)
    return _MULTI_DASH_RE.sub("-", stripped).strip("-")


def clean_contact_batch(records: Iterable[dict[str, str]]) -> dict[str, object]:
    """Sanitize raw user rows and report valid vs invalid record stats."""
    cleaned_rows: list[dict[str, str]] = []
    invalid_emails = 0
    invalid_phones = 0
    total = 0

    for row in records:
        total += 1
        email = sanitize_email(row.get("email", ""))
        phone = sanitize_phone(row.get("phone", ""))
        if email is None:
            invalid_emails += 1
        if phone is None:
            invalid_phones += 1
        cleaned_rows.append(
            {
                "name": normalize_whitespace(row.get("name", "")).title(),
                "email": email or "",
                "phone": phone or "",
                "sku": sanitize_sku(row.get("sku", "")),
            }
        )

    return {
        "total": total,
        "valid_emails": total - invalid_emails,
        "invalid_emails": invalid_emails,
        "valid_phones": total - invalid_phones,
        "invalid_phones": invalid_phones,
        "rows": cleaned_rows,
    }


def run_benchmark(n_rows: int = 20_000) -> dict[str, float]:
    """Benchmark precompiled sanitize helpers vs uncompiled per-row re.sub."""
    rng = random.Random(99)
    samples = [
        (f"  user.{i}@Example.COM ", f"+91 98{i % 10}65-{10000 + (i % 89999)}")
        for i in range(n_rows)
    ]
    rng.shuffle(samples)

    t0 = time.perf_counter()
    res_uncompiled = []
    for email, phone in samples:
        e = re.sub(r"\s+", "", email).lower()
        p = re.sub(r"\D+", "", phone)[-10:]
        res_uncompiled.append((e, f"+91{p}"))
    uncompiled_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    res_compiled = [
        (sanitize_email(email) or "", sanitize_phone(phone) or "")
        for email, phone in samples
    ]
    compiled_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "n_rows": float(n_rows),
        "uncompiled_re_ms": round(uncompiled_ms, 2),
        "compiled_sanitize_ms": round(compiled_ms, 2),
        "all_valid": float(sum(1 for e, p in res_compiled if e and p)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Regex data sanitizer benchmark")
    parser.add_argument("--rows", type=int, default=20_000)
    args = parser.parse_args()
    print(json.dumps(run_benchmark(args.rows), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
