from regex_sanitizer import (
    clean_contact_batch,
    mask_email,
    normalize_whitespace,
    sanitize_email,
    sanitize_phone,
    sanitize_sku,
)


def test_email_cleanup_and_masking():
    assert sanitize_email("  Hammad.Rizvi@Example.COM  ") == "hammad.rizvi@example.com"
    assert sanitize_email("not-an-email") is None
    assert mask_email("hammad@example.com") == "h***d@example.com"
    assert mask_email("ab@test.io") == "a***@test.io"


def test_phone_normalization_indian_variants():
    assert sanitize_phone("+91 98765-43210") == "+919876543210"
    assert sanitize_phone("09876543210") == "+919876543210"
    assert sanitize_phone("919876543210") == "+919876543210"
    assert sanitize_phone("12345") is None
    assert sanitize_phone("5555512345") is None


def test_sku_and_whitespace():
    assert normalize_whitespace("  hello   world \n ") == "hello world"
    assert sanitize_sku(" lap_01 / pro!! ") == "LAP-01-PRO"


def test_clean_contact_batch_counts():
    summary = clean_contact_batch(
        [
            {"name": "  ayaan khan ", "email": "AYAAN@MAIL.COM", "phone": "98765 43210", "sku": "sku 01"},
            {"name": "bad row", "email": "oops@", "phone": "999", "sku": "item__2"},
        ]
    )
    assert summary["total"] == 2
    assert summary["valid_emails"] == 1
    assert summary["invalid_emails"] == 1
    assert summary["valid_phones"] == 1
    assert summary["invalid_phones"] == 1
    assert summary["rows"][0]["name"] == "Ayaan Khan"
    assert summary["rows"][1]["sku"] == "ITEM-2"
