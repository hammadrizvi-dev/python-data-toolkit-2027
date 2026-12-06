# Web Server Log Parser & Latency Percentiles - Notes

## Problem Kya Tha?
Production web servers (Nginx / Apache) roz lakhs of text log lines likhte hain. Har line me IP, method, route, HTTP status code aur latency hoti hai, lekin beech-beech me `-` bytes ya broken text lines bhi aa sakti hain.

## Parsers Compare Kyu Kiye?
1. **`re.match(pattern_str, line)` loop:** Har line par regex compile/cache lookup overhead padta hai.
2. **Precompiled `LOG_PATTERN.match(line)`:** Pattern ek baar compile hota hai, readable rehta hai, aur clean groups nikaalta hai.
3. **Token String Split (`parse_line_split`):** Jab log format bilkul fixed ho, brackets `[]` aur quotes `""` par `index()`/`split()` regex engine se aur fast nikal sakta hai.

## Latency Percentiles (`p50 / p95 / p99`)
Average latency aksar jhooth bolti hai: agar 95% users 15 ms par load ho rahe hain aur 5% ko 400 ms lag raha hai, to **p95 / p99** turant slow tail pakad leta hai.

## Quick Run
```bash
pytest -v
python 04-web-log-parser/web_log_parser.py
```
