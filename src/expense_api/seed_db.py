import json
from pathlib import Path

if __package__:
    from .repository import add_expense
    from .service import with_approval
else:
    from repository import add_expense
    from service import with_approval


DATA_FILE = Path(__file__).resolve().parent / "data" / "expenses.json"


def seed_db() -> None:
    with DATA_FILE.open(encoding="utf-8") as json_file:
        expenses = json.load(json_file)

    for expense in expenses:
        add_expense(with_approval(expense), update_existing=True)

    print(f"Seeded {len(expenses)} expenses")


if __name__ == "__main__":
    seed_db()