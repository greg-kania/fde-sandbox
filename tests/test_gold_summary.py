import csv
import json

from gold_summary import gold_summary


def test_gold_summary_aggregates_rows(tmp_path):
    silver_csv = tmp_path / "silver.csv"
    output_json = tmp_path / "gold.json"

    with silver_csv.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=["email", "amount"])
        writer.writeheader()
        writer.writerows(
            [
                {"email": "a@example.com", "amount": "10.50"},
                {"email": "b@example.com", "amount": "20.25"},
            ]
        )

    result = gold_summary(silver_csv, output_json)

    assert result == {
        "row_count": 2,
        "total_amount": 30.75,
        "avg_amount": 15.38,
    }
    assert json.loads(output_json.read_text(encoding="utf-8")) == result


def test_gold_summary_handles_empty_silver_csv(tmp_path):
    silver_csv = tmp_path / "silver.csv"
    output_json = tmp_path / "gold.json"

    with silver_csv.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=["email", "amount"])
        writer.writeheader()

    result = gold_summary(silver_csv, output_json)

    assert result == {
        "row_count": 0,
        "total_amount": 0.0,
        "avg_amount": 0.0,
    }
    assert json.loads(output_json.read_text(encoding="utf-8")) == result
