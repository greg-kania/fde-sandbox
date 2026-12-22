import csv
import json

import pytest

from pipeline import run_pipeline


def _pipeline_records(caplog):
    return [
        json.loads(record.getMessage())
        for record in caplog.records
        if "pipeline" in record.name
        or record.getMessage().startswith("{")
    ]


def test_every_log_line_is_json_and_shares_correlation_id(tmp_path, caplog):
    bronze_csv = tmp_path / "bronze.csv"
    silver_csv = tmp_path / "silver.csv"
    gold_output = tmp_path / "gold.json"
    correlation_id = "contract-observability-run"

    with bronze_csv.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=["email", "amount"])
        writer.writeheader()
        writer.writerows(
            [
                {"email": "valid@example.com", "amount": "10.50"},
                {"email": "missing-at-sign", "amount": "7"},
            ]
        )

    with caplog.at_level("INFO", logger="pipeline"):
        run_pipeline(
            bronze_csv,
            silver_csv,
            gold_output,
            correlation_id=correlation_id,
        )

    records = _pipeline_records(caplog)
    assert records
    assert all(record["correlation_id"] == correlation_id for record in records)
    assert all(
        {"timestamp", "level", "correlation_id", "stage", "event"}
        <= record.keys()
        for record in records
    )


def test_failed_run_logs_pipeline_failed_with_stage_and_error_type(
    tmp_path,
    caplog,
):
    bronze_csv = tmp_path / "bronze.csv"
    silver_csv = tmp_path / "silver.csv"
    gold_output = tmp_path / "gold.json"

    with bronze_csv.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=["email"])
        writer.writeheader()
        writer.writerow({"email": "a@example.com"})

    with caplog.at_level("INFO", logger="pipeline"), pytest.raises(ValueError):
        run_pipeline(
            bronze_csv,
            silver_csv,
            gold_output,
            correlation_id="failed-observability-run",
        )

    records = _pipeline_records(caplog)
    failed = [record for record in records if record["event"] == "pipeline_failed"]
    assert len(failed) == 1
    assert failed[0]["stage"] == "bronze_to_silver"
    assert failed[0]["error_type"] == "ValueError"
