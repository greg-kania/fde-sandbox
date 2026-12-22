import csv
from pathlib import Path

from gold_summary import gold_summary
from validator import process_batch

REQUIRED_COLUMNS = ("email", "amount")


def _read_fieldnames(csv_path: Path) -> list[str]:
    with csv_path.open(newline="", encoding="utf-8") as csv_file:
        return csv.DictReader(csv_file).fieldnames or []


def _validate_bronze_schema(input_csv: Path) -> None:
    if input_csv.stat().st_size == 0:
        return

    fieldnames = _read_fieldnames(input_csv)
    missing = [name for name in REQUIRED_COLUMNS if name not in fieldnames]
    if missing:
        missing_names = ", ".join(missing)
        raise ValueError(
            f"Bronze schema violation: missing required columns: {missing_names}"
        )


def _validate_silver_handoff(silver_csv: Path) -> None:
    if silver_csv.stat().st_size == 0:
        return

    fieldnames = _read_fieldnames(silver_csv)
    missing = [name for name in REQUIRED_COLUMNS if name not in fieldnames]
    if missing:
        missing_names = ", ".join(missing)
        raise ValueError(
            f"Silver handoff schema violation: missing required columns: "
            f"{missing_names}"
        )

    with silver_csv.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        for row_number, row in enumerate(reader, start=2):
            email = row.get("email")
            if not isinstance(email, str) or "@" not in email:
                raise ValueError(
                    f"Silver handoff error on row {row_number}: "
                    "email must contain '@'"
                )

            try:
                amount = float(row.get("amount"))
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"Silver handoff error on row {row_number}: "
                    "amount must be a number greater than 0"
                ) from exc

            if amount <= 0:
                raise ValueError(
                    f"Silver handoff error on row {row_number}: "
                    "amount must be a number greater than 0"
                )


def run_pipeline(
    input_csv: Path | str,
    silver_csv: Path | str,
    gold_output: Path | str,
) -> dict:
    input_path = Path(input_csv)
    silver_path = Path(silver_csv)
    gold_path = Path(gold_output)
    quarantine_path = silver_path.parent / "quarantine.csv"

    _validate_bronze_schema(input_path)
    process_batch(input_path, silver_path, quarantine_path)
    _validate_silver_handoff(silver_path)

    return gold_summary(silver_path, gold_path)
