import csv
from pathlib import Path


def validate_row(row: dict) -> tuple[bool, str | None]:
    email = row.get("email")
    if not isinstance(email, str) or "@" not in email:
        return False, "email must contain '@'"

    try:
        amount = float(row.get("amount"))
    except (TypeError, ValueError):
        return False, "amount must be a number greater than 0"

    if amount <= 0:
        return False, "amount must be a number greater than 0"

    return True, None


def process_batch(
    input_csv: Path, silver_csv: Path, quarantine_csv: Path
) -> dict:
    silver_count = 0
    quarantine_count = 0

    with input_csv.open(newline="", encoding="utf-8") as input_file:
        reader = csv.DictReader(input_file)
        fieldnames = reader.fieldnames or []

        with (
            silver_csv.open("w", newline="", encoding="utf-8") as silver_file,
            quarantine_csv.open("w", newline="", encoding="utf-8") as quarantine_file,
        ):
            silver_writer = csv.DictWriter(silver_file, fieldnames=fieldnames)
            quarantine_writer = csv.DictWriter(
                quarantine_file, fieldnames=[*fieldnames, "error_reason"]
            )
            if fieldnames:
                silver_writer.writeheader()
                quarantine_writer.writeheader()

            for row in reader:
                is_valid, error_reason = validate_row(row)
                if is_valid:
                    silver_writer.writerow(row)
                    silver_count += 1
                else:
                    quarantine_writer.writerow(
                        {**row, "error_reason": error_reason}
                    )
                    quarantine_count += 1

    return {"silver": silver_count, "quarantine": quarantine_count}
