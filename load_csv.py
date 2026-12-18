import csv
import json
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent / "data"


def load_csv():
    expenses = []
    loaded_ids = set()
    skipped_ids = []

    with (DATA_DIR / "expenses.csv").open(newline="", encoding="utf-8") as csv_file:
        for row in csv.DictReader(csv_file):
            raw_id = row["id"]

            try:
                expense_id = int(raw_id)
                amount = float(row["amount"])
            except ValueError:
                skipped_ids.append(raw_id)
                continue

            if amount <= 0 or expense_id in loaded_ids:
                skipped_ids.append(str(expense_id))
                continue

            expenses.append(
                {
                    "id": expense_id,
                    "employee": row["employee"] or None,
                    "category": row["category"],
                    "amount": amount,
                    "status": "PENDING",
                }
            )
            loaded_ids.add(expense_id)

    with (DATA_DIR / "expenses.json").open("w", encoding="utf-8") as json_file:
        json.dump(expenses, json_file, indent=2)

    skipped_summary = ", ".join(skipped_ids)
    print(f"Loaded {len(expenses)}, skipped {len(skipped_ids)} (ids {skipped_summary})")


if __name__ == "__main__":
    load_csv()