import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from expense_api import load_csv, main
from expense_api.service import with_approval


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "src" / "expense_api" / "data"

EXPECTED_APPROVALS = {
    1: "AUTO_APPROVE",
    2: "AUTO_APPROVE",
    3: "MANAGER_REVIEW",
    4: "MANAGER_REVIEW",
    5: "FINANCE_REVIEW",
    6: "AUTO_APPROVE",
    7: "INVALID",
    8: "MANAGER_REVIEW",
    11: "FINANCE_REVIEW",
    12: "AUTO_APPROVE",
    13: "AUTO_APPROVE",
    14: "MANAGER_REVIEW",
    15: "MANAGER_REVIEW",
}


class ExpenseApiChecklistTests(unittest.TestCase):
    def setUp(self):
        self.expenses = json.loads((DATA_DIR / "expenses.json").read_text(encoding="utf-8"))
        self.client = TestClient(main.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

        self.patchers = [
            patch.object(main, "get_all_expenses", side_effect=self.get_all_expenses),
            patch.object(main, "get_expense", side_effect=self.get_expense),
            patch.object(main, "add_expense", side_effect=self.add_expense),
            patch.object(main, "delete_expense", side_effect=self.delete_expense),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def get_all_expenses(self):
        return [dict(expense) for expense in sorted(self.expenses, key=lambda row: row["id"])]

    def get_expense(self, expense_id):
        return next((row for row in self.expenses if row["id"] == expense_id), None)

    def add_expense(self, expense):
        if self.get_expense(expense["id"]) is not None:
            raise main.DuplicateExpenseError
        saved = dict(expense)
        self.expenses.append(saved)
        return saved

    def delete_expense(self, expense_id):
        expense = self.get_expense(expense_id)
        if expense is None:
            return False
        self.expenses.remove(expense)
        return True

    def test_load_csv_prints_expected_summary_and_writes_13_rows(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary_data = Path(temporary_directory)
            (temporary_data / "expenses.csv").write_bytes(
                (DATA_DIR / "expenses.csv").read_bytes()
            )
            output = io.StringIO()
            with patch.object(load_csv, "DATA_DIR", temporary_data):
                with contextlib.redirect_stdout(output):
                    load_csv.load_csv()

            rows = json.loads((temporary_data / "expenses.json").read_text(encoding="utf-8"))

        self.assertEqual(output.getvalue().strip(), "Loaded 13, skipped 3 (ids 9, 10, 5)")
        self.assertEqual(len(rows), 13)
        self.assertIsNone(next(row["employee"] for row in rows if row["id"] == 7))
        self.assertNotIn(9, {row["id"] for row in rows})
        self.assertNotIn(10, {row["id"] for row in rows})

    def test_get_all_expenses_and_approval_boundaries(self):
        response = self.client.get("/expenses")
        self.assertEqual(response.status_code, 200)
        rows = response.json()
        self.assertEqual(len(rows), 13)
        self.assertEqual(
            {row["id"]: row["approval"] for row in rows},
            EXPECTED_APPROVALS,
        )

        self.assertEqual(self.client.get("/expenses/8").json()["approval"], "MANAGER_REVIEW")
        self.assertEqual(self.client.get("/expenses/7").json()["approval"], "INVALID")
        self.assertEqual(self.client.get("/expenses/999").status_code, 404)

    def test_post_duplicate_summary_and_delete(self):
        expense = {
            "id": 20,
            "employee": "Test User",
            "category": "TRAVEL",
            "amount": 60000,
        }

        created = self.client.post("/expenses", json=expense)
        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json()["approval"], "FINANCE_REVIEW")
        self.assertEqual(self.client.post("/expenses", json=expense).status_code, 400)
        self.assertEqual(self.client.get("/summary").json()["total_claims"], 14)

        deleted = self.client.delete("/expenses/20")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(deleted.json(), {"deleted": 20})
        self.assertEqual(self.client.delete("/expenses/20").status_code, 404)

    def test_post_invalid_amounts_return_clear_422_errors(self):
        invalid_number = self.client.post(
            "/expenses",
            json={"id": 21, "employee": "Bad", "category": "MEALS", "amount": "abc"},
        )
        self.assertEqual(invalid_number.status_code, 422)
        self.assertRegex(invalid_number.json()["detail"][0]["msg"], re.compile("valid number"))

        negative_amount = self.client.post(
            "/expenses",
            json={"id": 22, "employee": "Neg", "category": "MEALS", "amount": -5},
        )
        self.assertEqual(negative_amount.status_code, 422)
        self.assertIn("greater than 0", negative_amount.json()["detail"][0]["msg"])

    def test_architecture_and_env_ignore_rules(self):
        main_source = (PROJECT_ROOT / "src" / "expense_api" / "main.py").read_text(
            encoding="utf-8"
        )
        repository_source = (
            PROJECT_ROOT / "src" / "expense_api" / "repository.py"
        ).read_text(encoding="utf-8")
        ignore_patterns = (PROJECT_ROOT / ".gitignore").read_text(
            encoding="utf-8"
        ).splitlines()

        self.assertNotRegex(main_source, r"\bopen\s*\(")
        self.assertNotIn("import json", main_source)
        self.assertNotRegex(main_source, r"\b(?:SELECT|INSERT|UPDATE|DELETE)\s")
        self.assertNotIn("determine_approval", repository_source)
        self.assertNotIn("AUTO_APPROVAL_LIMITS", repository_source)
        self.assertIn(".env", [pattern.strip() for pattern in ignore_patterns])
        self.assertEqual(
            {row["id"]: with_approval(row)["approval"] for row in self.expenses},
            EXPECTED_APPROVALS,
        )


if __name__ == "__main__":
    unittest.main()
