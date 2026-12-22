import csv
import json

import pytest

from pipeline import run_pipeline


def test_valid_end_to_end_handoff(tmp_path):
    bronze_csv = tmp_path / "bronze.csv"
    silver_csv = tmp_path / "silver.csv"
    gold_output = tmp_path / "gold.json"
    quarantine_csv = tmp_path / "quarantine.csv"

    with bronze_csv.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=["email", "amount"])
        writer.writeheader()
        writer.writerow({"email": "a@example.com", "amount": "10.50"})
        writer.writerow({"email": "b@example.com", "amount": "20.25"})

    result = run_pipeline(bronze_csv, silver_csv, gold_output)

    assert result == {
        "row_count": 2,
        "total_amount": 30.75,
        "avg_amount": 15.38,
    }
    assert json.loads(gold_output.read_text(encoding="utf-8")) == result
    with silver_csv.open(newline="", encoding="utf-8") as csv_file:
        silver_rows = list(csv.DictReader(csv_file))
    assert silver_rows == [
        {"email": "a@example.com", "amount": "10.50"},
        {"email": "b@example.com", "amount": "20.25"},
    ]
    with quarantine_csv.open(newline="", encoding="utf-8") as csv_file:
        quarantine_rows = list(csv.DictReader(csv_file))
    assert quarantine_rows == []


def test_empty_input_file_returns_empty_state(tmp_path):
    bronze_csv = tmp_path / "bronze.csv"
    silver_csv = tmp_path / "silver.csv"
    gold_output = tmp_path / "gold.json"
    bronze_csv.write_text("", encoding="utf-8")

    result = run_pipeline(bronze_csv, silver_csv, gold_output)

    assert result == {
        "row_count": 0,
        "total_amount": 0.0,
        "avg_amount": 0.0,
    }
    assert json.loads(gold_output.read_text(encoding="utf-8")) == result


def test_malformed_data_is_quarantined_exactly(tmp_path):
    bronze_csv = tmp_path / "bronze.csv"
    silver_csv = tmp_path / "silver.csv"
    gold_output = tmp_path / "gold.json"
    quarantine_csv = tmp_path / "quarantine.csv"

    with bronze_csv.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=["email", "amount"])
        writer.writeheader()
        writer.writerow({"email": "missing-at-sign", "amount": "7"})
        writer.writerow({"email": "negative@example.com", "amount": "-2"})

    result = run_pipeline(bronze_csv, silver_csv, gold_output)

    assert result == {
        "row_count": 0,
        "total_amount": 0.0,
        "avg_amount": 0.0,
    }
    with quarantine_csv.open(newline="", encoding="utf-8") as csv_file:
        quarantine_rows = list(csv.DictReader(csv_file))
    assert quarantine_rows == [
        {
            "email": "missing-at-sign",
            "amount": "7",
            "error_reason": "email must contain '@'",
        },
        {
            "email": "negative@example.com",
            "amount": "-2",
            "error_reason": "amount must be a number greater than 0",
        },
    ]


def test_missing_required_column_fails_explicitly(tmp_path):
    bronze_csv = tmp_path / "bronze.csv"
    silver_csv = tmp_path / "silver.csv"
    gold_output = tmp_path / "gold.json"

    with bronze_csv.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=["email"])
        writer.writeheader()
        writer.writerow({"email": "a@example.com"})

    with pytest.raises(
        ValueError,
        match="missing required columns: amount",
    ):
        run_pipeline(bronze_csv, silver_csv, gold_output)
