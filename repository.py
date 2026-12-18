from typing import Any

from psycopg.errors import UniqueViolation

if __package__:
    from .database import get_connection
else:
    from database import get_connection


class DuplicateExpenseError(Exception):
    pass


def get_all_expenses() -> list[dict[str, Any]]:
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM expenses ORDER BY id"
        ).fetchall()


def get_expense(expense_id: int) -> dict[str, Any] | None:
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM expenses WHERE id = %s",
            (expense_id,),
        ).fetchone()


def add_expense(
    expense: dict[str, Any],
    *,
    update_existing: bool = False,
) -> dict[str, Any]:
    insert_query = """
        INSERT INTO expenses (id, employee, category, amount, status, approval)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING *
    """
    upsert_query = """
        INSERT INTO expenses (id, employee, category, amount, status, approval)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            employee = EXCLUDED.employee,
            category = EXCLUDED.category,
            amount = EXCLUDED.amount,
            status = EXCLUDED.status,
            approval = EXCLUDED.approval
        RETURNING *
    """
    try:
        with get_connection() as connection:
            inserted = connection.execute(
                upsert_query if update_existing else insert_query,
                (
                    expense["id"],
                    expense.get("employee"),
                    expense["category"],
                    expense["amount"],
                    expense.get("status", "PENDING"),
                    expense.get("approval"),
                ),
            ).fetchone()
    except UniqueViolation as error:
        raise DuplicateExpenseError from error

    if inserted is None:
        raise RuntimeError("INSERT did not return the created expense")
    return inserted


def delete_expense(expense_id: int) -> bool:
    with get_connection() as connection:
        result = connection.execute(
            "DELETE FROM expenses WHERE id = %s",
            (expense_id,),
        )
        return result.rowcount > 0
