# Chunked CSV Stream Processor - Notes

## Problem Kya Tha?
Agar ek CSV file 2 GB ya 10 lakh+ rows ki hai aur hum `list(csv.DictReader(f))` kar dein, to poori file ek saath RAM me load hoti hai aur laptop hang ya `MemoryError` aa sakta hai.

## Constant-RAM Chunk Pattern
Hum file ko lazy generator (`iter_csv_chunks`) se `1,000` rows ke chote batches me padhte hain, totals/counts update karte hain, aur batch khatam hote hi RAM free ho jaati hai. Isse file chahe 50k rows ki ho ya 5 crore rows ki, Python ka peak heap memory almost flat rehta hai.

## Quick Run
```bash
pytest -v
python 05-chunked-csv-processor/chunked_csv_processor.py
```
