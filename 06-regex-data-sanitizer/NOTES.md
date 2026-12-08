# Regex Data Sanitizer - Notes

## Problem Kya Tha?
User forms aur CSV exports me emails upper/lowercase mix me hote hain (`User@GMAIL.com`), phone numbers alag formats (`098765...`, `+91 98765-43210`) me aate hain, aur product SKUs me extra spaces/symbols hote hain.

## Clean Design Points
- **Precompiled Patterns:** Module load par regex once compile hote hain (`_EMAIL_RE`, `_NON_DIGIT_RE`, `_SKU_CLEAN_RE`).
- **Fail-Safe Cleaning:** Invalid email/phone milne par script crash nahi hoti — clear `None` ya clean error count report me milta hai.
- **Masking Built-In:** Logs ya Analytics me poora email print karne ki jagah `mask_email()` safe privacy mask deta hai.

## Quick Run
```bash
pytest -v
python 06-regex-data-sanitizer/regex_sanitizer.py
```
