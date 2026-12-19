import csv
import json
from pathlib import Path


def gold_summary(silver_csv: Path, output_json: Path) -> dict:
    row_count = 0
    total_amount = 0.0

    with silver_csv.open("r", newline="", encoding="utf-8") as input_file:
        reader = csv.DictReader(input_file)
        for row in reader:
            row_count += 1
            total_amount += float(row["amount"])

    total_amount = round(total_amount, 2)
    avg_amount = round(total_amount / row_count, 2) if row_count else 0.0
    result = {
        "row_count": row_count,
        "total_amount": total_amount,
        "avg_amount": avg_amount,
    }

    with output_json.open("w", encoding="utf-8") as output_file:
        json.dump(result, output_file, indent=2)
        output_file.write("\n")

    return result
