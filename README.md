# python-data-toolkit-2027

[![Python Tests CI](https://img.shields.io/github/actions/workflow/status/hammadrizvi-dev/python-data-toolkit-2027/python-ci.yml?branch=main&style=flat-square&label=tests)](https://github.com/hammadrizvi-dev/python-data-toolkit-2027/actions)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue?style=flat-square)](https://www.python.org/)

Small, tested Python utilities, benchmarks, and CS fundamentals notes. Built using Python's standard library and verified with `pytest` on every push.

## Quick Start

```bash
git clone https://github.com/hammadrizvi-dev/python-data-toolkit-2027.git
cd python-data-toolkit-2027
python -m pip install pytest
pytest -v
```

## Event Frequency Counter & Benchmark

Comparing three ways to count `30,000` events across `400` unique keys in Python 3.12:

```mermaid
flowchart LR
    A["30,000 Events (400 keys)"] --> B{"Method"}
    B -->|"Nested list O(n*k)"| C["169.78 ms"]
    B -->|"dict.get() O(n)"| D["1.65 ms"]
    B -->|"Counter() C-level O(n)"| E["0.73 ms (232.8x faster)"]
```

<p align="center">
  <img src="docs/assets/event-counter-benchmark.png" alt="Event frequency counter benchmark" width="700">
</p>

## Modules

| Folder | What It Covers | Tests |
| :--- | :--- | :--- |
| `01-event-frequency/` | Counting events with list scan vs `dict.get()` vs `Counter`, plus benchmark and notes | 5 passing |
| `02-sliding-window/` | Fixed-size `O(n)` rolling mean (28.9x faster than slice sum) and variable two-pointer window | 6 passing |
| `03-nested-json-flattener/` | Recursive + iterative stack JSON flattening past recursion limit, list `explode`, schema alignment & CSV export | 12 passing |

## Nested JSON Flattener Benchmark

Flattening `5,000` nested checkout API payloads (`14` columns/row) plus a `1,201`-level deep chain against Python's `1,000` recursion limit:

```mermaid
flowchart LR
    A["Nested JSON Input"] --> B{"Method"}
    B -->|"Naive Copy DFS"| C["75.08 ms (Crashes >1000 depth)"]
    B -->|"Single-Pass DFS"| D["69.15 ms (Crashes >1000 depth)"]
    B -->|"Iterative Stack + Guard"| E["75.61 ms batch | 1.22 ms at 1,201 depth"]
```

<p align="center">
  <img src="docs/assets/nested-json-flattener-benchmark.png" alt="Nested JSON flattener benchmark" width="700">
</p>

## Sliding Window Benchmark

Rolling mean across `50,000` points with `window = 500` (`max float diff: 1.38e-12`):

```mermaid
flowchart LR
    A["50,000 Points (window=500)"] --> B{"Method"}
    B -->|"Re-sum slice O(n*k)"| C["112.02 ms"]
    B -->|"Add entering, drop leaving O(n)"| D["3.88 ms (28.9x faster)"]
```

<p align="center">
  <img src="docs/assets/sliding-window-benchmark.png" alt="Sliding window rolling mean benchmark" width="700">
</p>
