import csv

from validator import process_batch


def test_process_batch_writes_valid_and_quarantined_rows(tmp_path):
    bronze_csv = tmp_path / "bronze.csv"
    silver_csv = tmp_path / "silver.csv"
    quarantine_csv = tmp_path / "quarantine.csv"
    input_rows = [
        {"email": "valid@example.com", "amount": "10.5"},
        {"email": "missing-at-sign", "amount": "7"},
        {"email": "negative@example.com", "amount": "-2"},
    ]

    with bronze_csv.open("w", newline="", encoding="utf-8") as input_file:
        writer = csv.DictWriter(input_file, fieldnames=["email", "amount"])
        writer.writeheader()
        writer.writerows(input_rows)

    result = process_batch(bronze_csv, silver_csv, quarantine_csv)

    assert result == {"silver": 1, "quarantine": 2}

    with silver_csv.open(newline="", encoding="utf-8") as output_file:
        silver_rows = list(csv.DictReader(output_file))
    with quarantine_csv.open(newline="", encoding="utf-8") as output_file:
        quarantine_rows = list(csv.DictReader(output_file))

    assert silver_rows == [{"email": "valid@example.com", "amount": "10.5"}]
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
