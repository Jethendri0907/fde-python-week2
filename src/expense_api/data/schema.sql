CREATE TABLE IF NOT EXISTS public.expenses (
    id INTEGER PRIMARY KEY,
    employee TEXT,
    category TEXT NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    status TEXT NOT NULL DEFAULT 'PENDING',
    approval TEXT
);

ALTER TABLE public.expenses
ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'PENDING';

ALTER TABLE public.expenses
ADD COLUMN IF NOT EXISTS approval TEXT;
