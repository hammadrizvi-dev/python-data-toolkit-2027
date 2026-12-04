# Nested JSON Flattener & API Normalizer - Notes

## Problem Kya Tha?
REST aur webhook APIs hamesha flat SQL tables ke format me nahi aate. Data aata hai deeply nested `dict` aur `list` ke andar, aur alag-alag rows me optional keys gayab rehti hain (schema drift).

Agar har level par naya temporary dictionary copy karke merge karenge, ya sirf plain recursion use karenge:
1. Plain Python recursion `sys.getrecursionlimit()` (`1000` frames) ke baad `RecursionError` par crash kar jaata hai.
2. Circular object references infinite recursion me phans sakte hain.
3. Unaligned rows ko seedhe CSV/SQL me daalne par missing keys errors dete hain.

## Teen Important Features Is Module Me
1. **Single-Accumulator DFS vs Explicit Iterative Stack:**
   - `flatten_recursive`: Ek single result dictionary me seedha likhta hai (intermediate dict allocations avoid karta hai).
   - `flatten_iterative`: `collections.deque` aur enter/exit stack markers use karta hai, jisse `1,201` levels deep JSON bhi bina recursion crash ke `1.22 ms` me flatten hota hai.
2. **Teen List Handling Modes (`index`, `explode`, `json`):**
   - `index`: `items.0.sku`, `items.1.sku` (wide tabular columns).
   - `explode_and_flatten`: Multi-item order array ko alag-alag normalized rows me explode karta hai, aur agar array empty ho to parent order row ko preserve rakhta hai.
   - `json`: String leaves preserve karne ke liye.
3. **Production Guards:**
   - Active ancestor set se `Circular reference detected` error milta hai.
   - `normalize_api_payloads` sab rows ke union columns align karke CSV export ke liye `None` backfill karta hai.

## Verified Benchmark (`5,000` Nested Order Payloads, 14 Flattened Columns)
- Naive intermediate-copy recursion: `75.08 ms`
- Single-accumulator recursive DFS: `69.15 ms`
- Explicit iterative stack: `75.61 ms`
- Deep chain (`depth = 1,201`, Python recursion limit `1,000`): Recursive crashed (`RecursionError`), Iterative finished in `1.22 ms`

## Quick Run
```bash
python -m pytest -v
python 03-nested-json-flattener/nested_flattener.py --benchmark --records 5000
```
