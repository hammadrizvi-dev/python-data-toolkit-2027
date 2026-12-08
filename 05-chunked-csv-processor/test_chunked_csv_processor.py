import csv
import pytest

from chunked_csv_processor import (
    aggregate_csv_naive,
    aggregate_csv_streaming,
    iter_csv_chunks,
)


def _write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerows(rows)


def test_iter_csv_chunks_yields_exact_batches(tmp_path):
    csv_file = tmp_path / "orders.csv"
    _write_csv(
        csv_file,
        [
            ["id", "cat", "amount"],
            ["1", "books", "100"],
            ["2", "books", "200"],
            ["3", "home", "300"],
            ["4", "home", "400"],
            ["5", "books", "50"],
        ],
    )
    chunks = list(iter_csv_chunks(csv_file, chunk_size=2))
    assert [len(c) for c in chunks] == [2, 2, 1]


def test_streaming_matches_naive_and_skips_bad_numbers(tmp_path):
    csv_file = tmp_path / "mixed.csv"
    _write_csv(
        csv_file,
        [
            ["id", "cat", "amount"],
            ["1", "books", "100"],
            ["2", "books", "bad_price"],
            ["3", "home", "250.5"],
            ["4", "", "50"],
        ],
    )
    naive = aggregate_csv_naive(csv_file, "cat", "amount")
    streamed = aggregate_csv_streaming(csv_file, "cat", "amount", chunk_size=2)
    assert streamed["groups"] == naive
    assert streamed["invalid_rows"] == 1
    assert streamed["chunks_seen"] == 2
    assert streamed["groups"]["unknown"]["total"] == 50.0


def test_invalid_chunk_size_raises(tmp_path):
    csv_file = tmp_path / "empty.csv"
    csv_file.write_text("id,amount\n", encoding="utf-8")
    with pytest.raises(ValueError):
        list(iter_csv_chunks(csv_file, chunk_size=0))
