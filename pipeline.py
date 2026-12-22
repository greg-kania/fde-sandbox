import csv
import time
import uuid
from pathlib import Path

from gold_summary import gold_summary
from logger import emit_json_log
from validator import process_batch, validate_row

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


def _validate_silver_handoff(silver_csv: Path) -> int:
    if silver_csv.stat().st_size == 0:
        return 0

    fieldnames = _read_fieldnames(silver_csv)
    missing = [name for name in REQUIRED_COLUMNS if name not in fieldnames]
    if missing:
        missing_names = ", ".join(missing)
        raise ValueError(
            f"Silver handoff schema violation: missing required columns: "
            f"{missing_names}"
        )

    silver_count = 0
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
            silver_count += 1

    return silver_count


def _elapsed_ms(started_at: float) -> int:
    return max(0, round((time.monotonic() - started_at) * 1000))


def _emit_quarantine_events(
    input_csv: Path,
    correlation_id: str,
) -> None:
    with input_csv.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        for row_number, row in enumerate(reader, start=2):
            is_valid, reason = validate_row(row)
            if not is_valid:
                emit_json_log(
                    correlation_id,
                    "INFO",
                    "bronze_to_silver",
                    "row_quarantined",
                    row_number=row_number,
                    reason=reason,
                )


def _emit_pipeline_failed(
    correlation_id: str,
    stage: str,
    error: Exception,
    error_code: str,
) -> None:
    emit_json_log(
        correlation_id,
        "ERROR",
        stage,
        "pipeline_failed",
        error_type=type(error).__name__,
        error_code=error_code,
    )


def run_pipeline(
    input_csv: Path | str,
    silver_csv: Path | str,
    gold_output: Path | str,
    correlation_id: str | None = None,
) -> dict:
    run_correlation_id = correlation_id or str(uuid.uuid4())
    pipeline_started_at = time.monotonic()
    input_path = Path(input_csv)
    silver_path = Path(silver_csv)
    gold_path = Path(gold_output)
    quarantine_path = silver_path.parent / "quarantine.csv"

    emit_json_log(
        run_correlation_id,
        "INFO",
        "pipeline",
        "pipeline_started",
    )

    bronze_started_at = time.monotonic()
    try:
        _validate_bronze_schema(input_path)
        counts = process_batch(input_path, silver_path, quarantine_path)
        _emit_quarantine_events(input_path, run_correlation_id)
    except Exception as error:
        error_code = (
            "BRONZE_SCHEMA_VIOLATION"
            if isinstance(error, ValueError)
            else "BRONZE_PROCESSING_ERROR"
        )
        _emit_pipeline_failed(
            run_correlation_id,
            "bronze_to_silver",
            error,
            error_code,
        )
        raise

    emit_json_log(
        run_correlation_id,
        "INFO",
        "bronze_to_silver",
        "stage_completed",
        silver_count=counts["silver"],
        quarantine_count=counts["quarantine"],
        duration_ms=_elapsed_ms(bronze_started_at),
    )

    try:
        silver_started_at = time.monotonic()
        silver_count = _validate_silver_handoff(silver_path)
    except Exception as error:
        error_code = (
            "SILVER_SCHEMA_VIOLATION"
            if "schema violation" in str(error)
            else "SILVER_ROW_VIOLATION"
            if isinstance(error, ValueError)
            else "SILVER_PROCESSING_ERROR"
        )
        _emit_pipeline_failed(
            run_correlation_id,
            "silver_handoff",
            error,
            error_code,
        )
        raise

    emit_json_log(
        run_correlation_id,
        "INFO",
        "silver_handoff",
        "stage_completed",
        silver_count=silver_count,
        quarantine_count=0,
        duration_ms=_elapsed_ms(silver_started_at),
    )

    try:
        gold_started_at = time.monotonic()
        result = gold_summary(silver_path, gold_path)
    except Exception as error:
        _emit_pipeline_failed(
            run_correlation_id,
            "gold",
            error,
            "GOLD_PROCESSING_ERROR",
        )
        raise

    emit_json_log(
        run_correlation_id,
        "INFO",
        "gold",
        "stage_completed",
        row_count=result["row_count"],
        total_amount=result["total_amount"],
        avg_amount=result["avg_amount"],
        duration_ms=_elapsed_ms(gold_started_at),
    )

    emit_json_log(
        run_correlation_id,
        "INFO",
        "pipeline",
        "pipeline_completed",
        silver_count=counts["silver"],
        quarantine_count=counts["quarantine"],
        duration_ms=_elapsed_ms(pipeline_started_at),
        row_count=result["row_count"],
        total_amount=result["total_amount"],
        avg_amount=result["avg_amount"],
    )
    return result
