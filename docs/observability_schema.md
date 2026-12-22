# Pipeline Structured JSON Logging Specification

This specification defines one JSON object per log line for `run_pipeline()`.
Every record must be emitted as a complete UTF-8 JSON object on a single line.

## 1. Required base fields

Every JSON log line must contain exactly or at least these base fields:

| Field | JSON type | Requirement |
|---|---|---|
| `timestamp` | string | UTC timestamp in ISO 8601 format with a `Z` suffix, for example `2026-12-22T15:29:00.252Z`. |
| `level` | string | Log level: `INFO` for normal events or `ERROR` for `pipeline_failed`. |
| `correlation_id` | string | One pipeline-run identifier shared by every line for that run. It must not contain raw PII or secrets. |
| `stage` | string | Pipeline stage: `pipeline`, `bronze_to_silver`, `silver_handoff`, or `gold`. |
| `event` | string | One of the exact event names listed below. |

Unknown event names must not be emitted. Additional fields are allowed only
when their names and types are defined by the event below.

## 2. Event specification

### `pipeline_started`

Emitted once, after the run's `correlation_id` is created and before Bronze
schema validation begins.

| Field | JSON type | Required |
|---|---|---|
| `timestamp` | string | Yes |
| `level` | string | Yes |
| `correlation_id` | string | Yes |
| `stage` | string | Yes; always `pipeline` |
| `event` | string | Yes; always `pipeline_started` |

Example:

```json
{
  "timestamp": "2026-12-22T15:29:00.252Z",
  "level": "INFO",
  "correlation_id": "5d1b5d0a-6d6f-4f0e-a4df-0e52b4d7e88a",
  "stage": "pipeline",
  "event": "pipeline_started"
}
```

### `stage_completed`

Emitted once after each successfully completed pipeline stage. `duration_ms`
must be a non-negative integer measured with a monotonic clock. Row counts
must be non-negative integers.

#### Bronze-to-Silver validation stage

Use `stage: "bronze_to_silver"` after `process_batch()` completes:

| Field | JSON type | Meaning |
|---|---|---|
| `silver_count` | integer | Number of valid rows written to Silver. |
| `quarantine_count` | integer | Number of invalid rows written to quarantine. |
| `duration_ms` | integer | Bronze-to-Silver stage duration. |

The exact base fields and event field are also required.

#### Silver handoff validation stage

Use `stage: "silver_handoff"` after the handoff schema and row invariants pass:

| Field | JSON type | Meaning |
|---|---|---|
| `silver_count` | integer | Number of Silver rows successfully checked. |
| `quarantine_count` | integer | Always `0`; no quarantine occurs during handoff validation. |
| `duration_ms` | integer | Silver handoff validation duration. |

#### Gold aggregation stage

Use `stage: "gold"` after `gold_summary()` completes:

| Field | JSON type | Meaning |
|---|---|---|
| `row_count` | integer | Number of Silver rows aggregated. |
| `total_amount` | number | The Gold total, rounded to two decimal places. |
| `avg_amount` | number | The Gold average, rounded to two decimal places. |
| `duration_ms` | integer | Gold aggregation duration. |

Example:

```json
{
  "timestamp": "2026-12-22T15:29:00.275Z",
  "level": "INFO",
  "correlation_id": "5d1b5d0a-6d6f-4f0e-a4df-0e52b4d7e88a",
  "stage": "bronze_to_silver",
  "event": "stage_completed",
  "silver_count": 1,
  "quarantine_count": 2,
  "duration_ms": 7
}
```

### `row_quarantined`

Emit once for each quarantined Bronze row while `process_batch()` performs
Silver validation.

| Field | JSON type | Requirement |
|---|---|---|
| `stage` | string | Always `bronze_to_silver`. |
| `row_number` | integer | CSV data row number, starting at 2 to account for the header. |
| `reason` | string | Exactly `"email must contain '@'"` or `"amount must be a number greater than 0"`. |

Do not include `email`, `amount`, the raw row, or a file path as a field. This
event is not emitted for a row that passes validation.

Example:

```json
{
  "timestamp": "2026-12-22T15:29:00.261Z",
  "level": "INFO",
  "correlation_id": "5d1b5d0a-6d6f-4f0e-a4df-0e52b4d7e88a",
  "stage": "bronze_to_silver",
  "event": "row_quarantined",
  "row_number": 3,
  "reason": "email must contain '@'"
}
```

### `pipeline_completed`

Emitted once after all stages and Gold output succeed.

| Field | JSON type | Meaning |
|---|---|---|
| `stage` | string | Always `pipeline`. |
| `silver_count` | integer | Number of valid Silver rows. |
| `quarantine_count` | integer | Number of quarantined Bronze rows. |
| `duration_ms` | integer | End-to-end pipeline duration. |
| `row_count` | integer | Number of rows in the Gold summary. |
| `total_amount` | number | The final Gold total. |
| `avg_amount` | number | The final Gold average. |

Example:

```json
{
  "timestamp": "2026-12-22T15:29:00.310Z",
  "level": "INFO",
  "correlation_id": "5d1b5d0a-6d6f-4f0e-a4df-0e52b4d7e88a",
  "stage": "pipeline",
  "event": "pipeline_completed",
  "silver_count": 1,
  "quarantine_count": 2,
  "duration_ms": 58,
  "row_count": 1,
  "total_amount": 10.5,
  "avg_amount": 10.5
}
```

### `pipeline_failed`

Emitted once when any pipeline stage raises an exception. Emit as soon as the
failure is caught at the pipeline boundary.

| Field | JSON type | Meaning |
|---|---|---|
| `stage` | string | Stage where the failure occurred: `bronze_to_silver`, `silver_handoff`, or `gold`. |
| `level` | string | Always `ERROR`. |
| `error_type` | string | Python exception class name, for example `ValueError`, `FileNotFoundError`, or `KeyError`. |
| `error_code` | string | Stable, non-secret failure code; for example `BRONZE_SCHEMA_VIOLATION`, `SILVER_SCHEMA_VIOLATION`, `SILVER_ROW_VIOLATION`, or `GOLD_PROCESSING_ERROR`. |

Raw exception messages, stack traces, row contents, credentials, and secrets
must not be logged. The pipeline may return or re-raise the original exception
after emitting this event.

Example:

```json
{
  "timestamp": "2026-12-22T15:29:00.283Z",
  "level": "ERROR",
  "correlation_id": "5d1b5d0a-6d6f-4f0e-a4df-0e52b4d7e88a",
  "stage": "silver_handoff",
  "event": "pipeline_failed",
  "error_type": "ValueError",
  "error_code": "SILVER_ROW_VIOLATION"
}
```

## 3. Required fields summary

The following base fields are mandatory on every line:

- `timestamp`
- `level`
- `correlation_id`
- `stage`
- `event`

All line records must include the exact `event` values specified above. No
other event names are valid.

## 4. Redaction and privacy rules

Raw PII or secrets must never be written to JSON log lines. This explicitly
includes:

- Email addresses and any other customer or user identifiers.
- Names, addresses, phone numbers, account identifiers, and amounts if they
  are sourced from PII-bearing row data.
- API keys, passwords, tokens, cookies, authorization headers, connection
  strings, private keys, or secret file contents.
- Raw CSV rows, raw exception messages, and raw file contents.

Log only the safe identifiers and values defined by this specification:
correlation IDs, stage names, event names, row numbers, quarantine reasons,
counts, durations, Gold aggregate values, and stable error codes. Any additional
field must be reviewed as non-PII and non-secret before emission. Redaction
must occur before serialization; substring masking after logging is not
sufficient.
