from fastapi import FastAPI, HTTPException

if __package__:
    from .models import Expense
    from .repository import (
        DuplicateExpenseError,
        add_expense,
        delete_expense,
        get_all_expenses,
        get_expense,
    )
    from .service import summarize, with_approval
else:
    from models import Expense
    from repository import (
        DuplicateExpenseError,
        add_expense,
        delete_expense,
        get_all_expenses,
        get_expense,
    )
    from service import summarize, with_approval


app = FastAPI()


@app.get("/expenses")
def list_expenses():
    return [with_approval(expense) for expense in get_all_expenses()]


@app.get("/expenses/{expense_id}")
def read_expense(expense_id: int):
    expense = get_expense(expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    return with_approval(expense)


@app.post("/expenses")
def create_expense(expense: Expense):
    if get_expense(expense.id) is not None:
        raise HTTPException(status_code=400, detail="Expense ID already exists")

    try:
        saved_expense = add_expense(with_approval(expense.model_dump()))
    except DuplicateExpenseError as error:
        raise HTTPException(
            status_code=400,
            detail="Expense ID already exists",
        ) from error

    return with_approval(saved_expense)


@app.delete("/expenses/{expense_id}")
def remove_expense(expense_id: int):
    if not delete_expense(expense_id):
        raise HTTPException(status_code=404, detail="Expense not found")
    return {"deleted": expense_id}


@app.get("/summary")
def expense_summary():
    return summarize(get_all_expenses())