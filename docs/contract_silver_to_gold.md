# Silver-to-Gold Integration Contract

This document defines the boundary between `process_batch()` in `validator.py`
(Silver producer) and `gold_summary()` in `gold_summary.py` (Gold consumer).

## 1. Input/Output Schema

### Silver CSV input

`gold_summary()` accepts a UTF-8 CSV file containing a header row. The Silver
contract requires these exact column names:

| Column | CSV type | Meaning |
|---|---|---|
| `email` | string | Email value accepted by the Silver validator. It is not used by Gold aggregation. |
| `amount` | string representation of a number | Positive numeric value supplied to Gold as text and converted with `float()`. |

The CSV `amount` value must be convertible to a Python `float`. Rows with
missing or non-numeric `amount` values are outside the valid Silver contract.

Additional Silver columns are permitted at the boundary. `validator.py`
preserves input columns and row values, and `gold_summary()` ignores columns
other than `amount`. Extra values must not alter the aggregation. `email` is
the only required business column, but it is informational to Gold.

If the header is `email,amount` and contains no data rows, the Silver input is
valid and represents an empty batch.

### Gold JSON output

`gold_summary()` writes to the supplied output path and returns the same object:

| Field | Python/JSON type | Calculation |
|---|---|---|
| `row_count` | `int` | Number of data rows read from the Silver CSV. |
| `total_amount` | `float` | Sum of all `amount` values, rounded to two decimal places. |
| `avg_amount` | `float` | `total_amount / row_count`, rounded to two decimal places; `0.0` when `row_count` is zero. |

The JSON file is UTF-8, formatted with an indent of 2, and ends with a newline.
Zero-value numeric JSON is written as `0.0`, not integer `0`.

## 2. Empty-input behavior

Each of these cases produces `{"row_count": 0, "total_amount": 0.0,
"avg_amount": 0.0}` and writes that object to `output_json`:

- A Silver CSV with the `email,amount` header and no data rows.
- An otherwise empty Silver CSV with no header and no data rows.

For both cases, `avg_amount` is set directly to `0.0` without division by zero.

An existing output file is overwritten. The parent directory of `output_json`
must already exist.

## 3. Error handling contract

### Silver validation: quarantine, do not raise

`validate_row()` returns a `(bool, error_reason)` result for known row-level
validation failures:

- An email is invalid when it is not a string or does not contain `@`.
- An amount is invalid when it is missing, cannot be converted to `float`, or
  is less than or equal to zero.

For a row that fails validation, `process_batch()` writes the original row
fields plus `error_reason` to `quarantine_csv` and increments the quarantine
count. Validation does not stop processing the remaining rows.

The quarantine reason values are exact:

- `"email must contain '@'"`
- `"amount must be a number greater than 0"`

The quarantine CSV uses the input field names followed by `error_reason`. It
contains no invalid row that is also written to Silver.

### Gold: raise exceptions; no quarantine

`gold_summary()` does not perform Silver validation and does not write a
quarantine file. It raises, rather than skipping rows, for:

- Missing or inaccessible Silver or output paths.
- A data row whose `amount` cannot be read or converted to `float`, because
  direct conversion raises `ValueError` or `TypeError`.
- A data row with no `amount` column/value, because `row["amount"]` raises
  `KeyError`.
- CSV or JSON I/O failures, including encoding, permission, and path errors.

These exceptions are process-level or file-level failures: Gold does not catch
them or continue with partial aggregation.

## 4. Invariants

- Every Silver data row is valid only if `email` contains `@` and `amount`
  converts to a number greater than zero.
- Valid Silver rows are preserved verbatim in the Silver CSV and are exactly
  the rows Gold may aggregate.
- Gold row count equals the number of CSV data rows it reads, including
  duplicate records. There is no deduplication or grouping.
- Gold numeric conversion is based on the `amount` text in each row, without
  currency conversion or formatting normalization.
- Gold writes and returns the same three fields:
  `row_count`, `total_amount`, and `avg_amount`.
- `total_amount` and `avg_amount` are rounded to two decimal places with Python
  `round()`.
- Empty Silver input has no division and produces the exact zero-object defined
  above.
- Gold does not mutate or rewrite the Silver CSV.
- Invalid email values and non-numeric or non-positive amounts are removed to
  quarantine by the Silver producer and must not enter Gold.
