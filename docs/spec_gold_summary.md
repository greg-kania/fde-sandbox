FR-1: Read rows from silver_csv (email, amount).

FR-2: Compute row_count (int), total_amount (float, rounded to 2 decimal places), and avg_amount (float, rounded to 2 decimal places).

FR-3: If silver_csv has only headers (0 data rows), output {"row_count": 0, "total_amount": 0.0, "avg_amount": 0.0} without raising a division-by-zero error.

FR-4: Write the result as formatted JSON to output_json and return the same dict.

Data Contracts: Define exact input CSV columns and output JSON keys/types.

Out of Scope: Add at least 3 explicit exclusions (e.g., no pandas, no CLI interface, no currency conversion, no modification to validator.py).

Acceptance Criteria: List exact test names to create in tests/test_gold_summary.py and the exact command pytest -v passing with 0 failures.