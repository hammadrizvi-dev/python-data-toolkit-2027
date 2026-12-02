# Event Frequency Counter - Notes

## Problem Kya Tha?
Log files, clickstreams ya API events me har event kitni baar aaya ye count karna common data task hai. Agar hum ek list of `[key, count]` me har bar scan karenge (`for pair in seen`), to `n` events aur `k` unique keys par complexity **`O(n * k)`** chali jaati hai.

## Teen Approaches Ka Difference
1. **Nested List Scan (`O(n * k)`):** Har naye event par purani saari keys linearly check hoti hain. Chhote data par chalta hai, par `30,000` events x `400` keys par turant bottleneck ban jaata hai.
2. **Python `dict.get()` (`O(n)`):** Hash table lookup average `O(1)` hota hai, isliye total time linear `O(n)` ho jaata hai.
3. **`collections.Counter` (C-level `O(n)`):** Same hash table algorithm hai, par counting loop CPython ke andar C me chalta hai — Python bytecode loop overhead hat jaata hai, isliye `dict.get()` se bhi ~2–3x faster aata hai.

## Edge Cases Covered in `pytest`
- Empty iterable input (`[]` -> `{}`)
- Deterministic `top_k_events` tie-breaking: pehle count descending, fir key name ascending (`(-item[1], item[0])`)
- Negative `k` par explicit `ValueError`

## Quick Run
```bash
pytest -v
python 01-event-frequency/event_counter.py
```
