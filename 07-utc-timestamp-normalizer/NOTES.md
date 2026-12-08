# UTC Timestamp Normalizer - Notes

## Problem Kya Tha?
Alag-alag systems timestamps alag formats me bhejte hain: koi IST (`+05:30`), koi UTC (`Z`), koi Unix seconds (`1796788800`), koi milliseconds, aur koi local slash format (`09/12/2026 09:30`). Inhe bina timezone normalize kiye sort ya join karne par dashboard ke hours galat aate hain.

## Flow
```mermaid
flowchart LR
    A["Raw Input (ISO / Slash / Epoch)"] --> B{"Numeric or Digits?"}
    B -->|"Yes (|ts| >= 1e11)"| C["Divide by 1000 -> UTC Epoch"]
    B -->|"No -> ISO or Strptime"| D{"Has Timezone?"}
    D -->|"No (Naive)"| E["Attach Cached _resolve_tz(default_tz)"]
    D -->|"Yes"| F["Convert .astimezone(UTC)"]
    E --> F
    C --> G["YYYY-MM-DDTHH:MM:SSZ"]
    F --> G
```

## Solution & Real Windows Bugs Caught
- `ZoneInfo("Asia/Kolkata")` naive dates par lagakar `.astimezone(timezone.utc)` se sab ek standard **`YYYY-MM-DDTHH:MM:SSZ`** format me convert hote hain.
- **Windows `tzdata` fallback:** Windows par bina extra `tzdata` package ke `ZoneInfoNotFoundError` aa sakta hai, isliye `@lru_cache` helper `_resolve_tz()` cleanly fixed `timedelta(hours=5, minutes=30)` fallback use karta hai.
- **Windows negative epoch bug:** Windows par `datetime.fromtimestamp(-86400, tz=timezone.utc)` `OSError: [Errno 22]` throw karta hai. `_EPOCH_UTC + timedelta(seconds=ts)` use karne se pre-1970 timestamps bhi Windows aur Linux dono par bina error chalte hain.
- **Batch resilience:** `normalize_timestamp_batch()` invalid rows (`None`, `NaN`, `bool`, broken strings) ko `None` mark karke error counter me track karta hai bina pipeline abort kiye.

## Quick Run
```bash
python -m pytest -v
python 07-utc-timestamp-normalizer/utc_normalizer.py --value "2026-12-09T09:30:00+05:30"
python 07-utc-timestamp-normalizer/utc_normalizer.py --benchmark
```
