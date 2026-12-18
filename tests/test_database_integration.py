import os
import unittest

from psycopg.errors import CheckViolation

from expense_api.database import get_connection
from expense_api.repository import add_expense, delete_expense, get_expense
from expense_api.service import with_approval


@unittest.skipUnless(
    os.getenv("RUN_DB_INTEGRATION_TESTS") == "1",
    "Set RUN_DB_INTEGRATION_TESTS=1 to run against the configured PostgreSQL database",
)
class DatabaseIntegrationTests(unittest.TestCase):
    def test_count_check_constraint_and_persistence_across_connections(self):
        with get_connection() as connection:
            count = connection.execute(
                "SELECT COUNT(*) AS count FROM public.expenses"
            ).fetchone()["count"]
            self.assertEqual(count, 13)

            test_id = -1
            while connection.execute(
                "SELECT EXISTS (SELECT 1 FROM public.expenses WHERE id = %s)",
                (test_id,),
            ).fetchone()["exists"]:
                test_id -= 1

            with self.assertRaises(CheckViolation):
                with connection.transaction():
                    connection.execute(
                        """
                        INSERT INTO public.expenses
                            (id, employee, category, amount, status)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (test_id, "Constraint Test", "TRAVEL", -1, "PENDING"),
                    )

            test_id = max(
                connection.execute(
                    "SELECT COALESCE(MAX(id), 0) AS max_id FROM public.expenses"
                ).fetchone()["max_id"]
                + 1,
                100_000,
            )

        expense = with_approval(
            {
                "id": test_id,
                "employee": "Persistence Test",
                "category": "TRAVEL",
                "amount": 100.0,
                "status": "PENDING",
            }
        )
        try:
            add_expense(expense)
            persisted = get_expense(test_id)
            self.assertIsNotNone(persisted)
            self.assertEqual(persisted["approval"], expense["approval"])
        finally:
            delete_expense(test_id)


if __name__ == "__main__":
    unittest.main()
