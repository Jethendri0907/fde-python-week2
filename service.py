import math
from collections import defaultdict
from typing import Any, Literal


Approval = Literal[
    "INVALID",
    "FINANCE_REVIEW",
    "MANAGER_REVIEW",
    "AUTO_APPROVE",
]

AUTO_APPROVAL_LIMITS = {
    "TRAVEL": 10_000,
    "MEALS": 1_000,
    "EQUIPMENT": 5_000,
    "TRAINING": 10_000,
}
FINANCE_REVIEW_LIMIT = 50_000
APPROVALS = ("AUTO_APPROVE", "MANAGER_REVIEW", "FINANCE_REVIEW", "INVALID")


def determine_approval(expense: dict[str, Any]) -> Approval:
    employee = expense.get("employee")
    category = expense.get("category")

    try:
        amount = float(expense.get("amount"))
    except (TypeError, ValueError):
        return "INVALID"

    if (
        not isinstance(employee, str)
        or not employee.strip()
        or category not in AUTO_APPROVAL_LIMITS
        or not math.isfinite(amount)
        or amount <= 0
    ):
        return "INVALID"

    if amount > FINANCE_REVIEW_LIMIT:
        return "FINANCE_REVIEW"
    if amount >= AUTO_APPROVAL_LIMITS[category]:
        return "MANAGER_REVIEW"
    return "AUTO_APPROVE"


def with_approval(expense: dict[str, Any]) -> dict[str, Any]:
    return {**expense, "approval": determine_approval(expense)}


def summarize(expenses: list[dict[str, Any]]) -> dict[str, Any]:
    by_approval = {approval: 0 for approval in APPROVALS}
    by_category: defaultdict[str, list[float]] = defaultdict(list)
    amounts = []

    for expense in expenses:
        amount = float(expense["amount"])
        approval = expense.get("approval", determine_approval(expense))
        category = expense["category"]

        by_approval[approval] += 1
        by_category[category].append(amount)
        amounts.append(amount)

    return {
        "total_claims": len(expenses),
        "total_amount": round(math.fsum(amounts), 2),
        "by_approval": by_approval,
        "by_category": {
            category: round(math.fsum(category_amounts), 2)
            for category, category_amounts in by_category.items()
        },
    }
