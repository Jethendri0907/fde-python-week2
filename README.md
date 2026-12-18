# Expense API

A small FastAPI service for storing and reviewing employee expenses in PostgreSQL. It provides CRUD endpoints, calculates an approval decision for each expense, and reports aggregate totals.

## Features

- PostgreSQL persistence through Psycopg 3.
- Pydantic request validation.
- Approval decisions based on employee, category, and amount.
- CSV-to-JSON data loading and repeatable database seeding.
- FastAPI interactive documentation at `/docs`.

## Requirements

- Python 3.10 or newer.
- PostgreSQL running locally or reachable over the network.
- A PostgreSQL database and user with permission to create and modify the `public.expenses` table.

The supplied environment example uses PostgreSQL on port `5432`, database `expensedb`, and user `postgres`.

## Setup

Run these commands from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
# Skip this if you already have a .env file.
cp .env.example .env
```

Edit `.env` and set `DATABASE_URL` to match your PostgreSQL credentials. The example format is:

```dotenv
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/expensedb
```

Replace `YOUR_PASSWORD`; do not commit `.env` or share its contents. If your PostgreSQL user or database differs, update the URL accordingly.

Create the database if it does not already exist, then apply the schema from the repository root:

```bash
createdb -U postgres expensedb
psql -U postgres -d expensedb -f src/expense_api/data/schema.sql
```

If the database already exists, omit `createdb`. The schema creates `public.expenses` if needed and adds the `status` and `approval` columns to an existing table when they are missing.

## Load and seed sample data

From the repository root, activate the virtual environment if needed, then run:

```bash
cd src/expense_api
python load_csv.py
python seed_db.py
```

`load_csv.py` reads `data/expenses.csv`, writes accepted rows to `data/expenses.json`, and reports skipped rows. With the supplied CSV, it prints:

```text
Loaded 13, skipped 3 (ids 9, 10, 5)
```

`seed_db.py` inserts the JSON records into PostgreSQL. It is safe to rerun: records with existing IDs are updated from the JSON data.

## Run the API

Start Uvicorn from `src/expense_api`:

```bash
uvicorn src.expense_api.main:app --reload --port 8001
```

The API is available at `http://127.0.0.1:8000`. Interactive Swagger UI is at `http://127.0.0.1:8000/docs`; ReDoc is at `http://127.0.0.1:8000/redoc`.

## Approval rules

The `approval` field is calculated by the service and included in expense responses. It is not accepted as a client-controlled field.

| Decision | Rule |
| --- | --- |
| `INVALID` | Employee is missing, null, or blank; category is not one of the supported categories; or amount is not finite or is non-positive. |
| `FINANCE_REVIEW` | Amount is greater than `50,000`. |
| `MANAGER_REVIEW` | Amount is at least the category's auto-approval limit and no more than `50,000`. |
| `AUTO_APPROVE` | Amount is below the category's auto-approval limit. |

| Category | Manager review starts at |
| --- | ---: |
| `TRAVEL` | `10,000` |
| `MEALS` | `1,000` |
| `EQUIPMENT` | `5,000` |
| `TRAINING` | `10,000` |

For example, an expense of exactly `50,000` is not a finance review; it is evaluated against its category limit. API requests with non-positive amounts are rejected by Pydantic with `422` before approval is calculated. Existing database records can still receive `INVALID` if their employee or category is invalid.

## API reference

All endpoints return JSON. Amounts must be greater than zero for API-created expenses. `employee` may be omitted or set to `null`; `status` defaults to `PENDING`.

### `GET /expenses`

Returns all expenses ordered by ID, each with a calculated `approval`.

```bash
curl http://127.0.0.1:8000/expenses
```

**Response:** `200 OK`, JSON array.

### `GET /expenses/{expense_id}`

Returns one expense, including its calculated `approval`.

```bash
curl http://127.0.0.1:8000/expenses/8
```

**Responses:** `200 OK`; `404 Not Found` with `{"detail":"Expense not found"}` if the ID does not exist.

### `POST /expenses`

Creates an expense. The API calculates and stores its approval decision.

```bash
curl -X POST http://127.0.0.1:8000/expenses \
  -H "Content-Type: application/json" \
  -d '{
    "id": 20,
    "employee": "Test User",
    "category": "TRAVEL",
    "amount": 60000
  }'
```

Expense fields:

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `id` | integer | Yes | Primary key; must be unique. |
| `employee` | string or `null` | No | Omitted values default to `null`. A missing/blank employee results in `INVALID` approval. |
| `category` | string | Yes | Supported categories are `TRAVEL`, `MEALS`, `EQUIPMENT`, and `TRAINING`. Other strings are stored but receive `INVALID` approval. |
| `amount` | number | Yes | Must be greater than zero. |
| `status` | string | No | Defaults to `PENDING`. |

**Responses:** `200 OK` with the created expense and its approval; `400 Bad Request` with `{"detail":"Expense ID already exists"}` for a duplicate ID; `422 Unprocessable Entity` for invalid request data, such as a non-numeric or non-positive amount.

Example response:

```json
{
  "id": 20,
  "employee": "Test User",
  "category": "TRAVEL",
  "amount": 60000,
  "status": "PENDING",
  "approval": "FINANCE_REVIEW"
}
```

### `DELETE /expenses/{expense_id}`

Deletes an expense by ID.

```bash
curl -X DELETE http://127.0.0.1:8000/expenses/20
```

**Responses:** `200 OK` with `{"deleted":20}`; `404 Not Found` with `{"detail":"Expense not found"}` if the ID does not exist.

### `GET /summary`

Returns aggregate totals for all stored expenses:

- `total_claims`: number of expenses.
- `total_amount`: sum of amounts, rounded to two decimal places.
- `by_approval`: counts for `AUTO_APPROVE`, `MANAGER_REVIEW`, `FINANCE_REVIEW`, and `INVALID`.
- `by_category`: amount totals grouped by category.

```bash
curl http://127.0.0.1:8000/summary
```

## Database schema

The `public.expenses` table contains:

| Column | Type | Constraints / default |
| --- | --- | --- |
| `id` | `INTEGER` | Primary key |
| `employee` | `TEXT` | Nullable |
| `category` | `TEXT` | Not null |
| `amount` | `NUMERIC(12, 2)` | Not null; must be greater than zero |
| `status` | `TEXT` | Not null; defaults to `PENDING` |
| `approval` | `TEXT` | Nullable |

The database `CHECK` constraint prevents non-positive amounts even when rows are inserted without using the API.

## Project layout

```text
src/expense_api/
├── data/
│   ├── expenses.csv       # Input sample data
│   ├── expenses.json      # Generated loader output and seeder input
│   └── schema.sql         # PostgreSQL table definition and column migrations
├── database.py            # DATABASE_URL loading and Psycopg connection
├── load_csv.py            # CSV validation and JSON generation
├── main.py                # FastAPI routes
├── models.py              # Pydantic request model
├── repository.py          # PostgreSQL queries
├── seed_db.py             # Idempotent JSON-to-database seeder
└── service.py             # Approval rules and summary calculations
```

## Tests

Install the test dependency and run the unit/API checklist from the repository root:

```bash
python -m pip install -r requirements-test.txt
PYTHONPATH=src python -m unittest discover -s tests -v
```

The PostgreSQL integration test is opt-in. It checks the configured database for the expected 13 seed rows, verifies the amount constraint, and checks persistence across connections. Run it only against a test database:

```bash
RUN_DB_INTEGRATION_TESTS=1 PYTHONPATH=src python -m unittest discover -s tests -v
```

## Configuration and security

- Keep database credentials in the ignored `.env` file. `.env.example` contains a placeholder only.
- Do not commit `.env` or put credentials in source code.
- The API does not currently implement authentication or authorization; run it only in a trusted environment.
