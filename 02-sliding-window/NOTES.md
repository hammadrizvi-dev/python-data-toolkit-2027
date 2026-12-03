# Sliding Window Rolling Metrics - Notes

## Problem Kya Tha?
Time-series data (jaise rolling average revenue, moving latency, ya request rate) calculate karte waqt agar har step par `sum(values[i-k+1 : i+1])` chalayenge, to har element `k` baar dubara add hota hai (`O(n * k)`).

## Do Patterns Covered
1. **Fixed-Size Sliding Window (`O(n)`):**
   - Pehle initial `window` elements ka sum nikalo.
   - Har agle step par sirf 2 operations karo: `running_sum += entering - leaving`.
   - `50,000` points aur `window = 500` par naive slice sum se kai guna tez chalta hai, aur float precision drift `< 1e-8` rehta hai.
2. **Variable-Size Two-Pointer Window (`O(n)`):**
   - Jab window size fixed na ho (e.g., longest contiguous request batch jiska total latency `<= max_sum` rahe), tab `right` pointer expand karta hai aur budget cross hone par `left` pointer shrink karta hai.
   - Har index max 2 baar visit hota hai, isliye worst case bhi `O(n)` rehta hai (non-negative values zaroori hain).

## Quick Run
```bash
pytest -v
python 02-sliding-window/sliding_window.py
```
