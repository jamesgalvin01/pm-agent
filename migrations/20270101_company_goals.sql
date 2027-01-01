-- Company goals, by year (goals.py). Adds one new table and touches nothing else.
-- goals.ensure_schema() runs this file the first time Home or Goals loads, so it
-- has to stay safe to run more than once.
CREATE TABLE IF NOT EXISTS company_goals (
    id          SERIAL PRIMARY KEY,
    year        INTEGER NOT NULL,
    title       TEXT NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'reach',   -- reach | build (checked each quarter) | limit (stay at or under)
    unit        TEXT NOT NULL DEFAULT '',        -- '' | '$' | '%'
    target      NUMERIC,                         -- the number to reach, or the limit; NULL = no number, just done or not
    progress    NUMERIC,                         -- how far along, in the same unit as target; NULL = not entered yet
    q1          NUMERIC,                         -- 'build' only: running totals to reach by Mar 31, Jun 30 and
    q2          NUMERIC,                         -- Sep 30. All NULL = even quarters. The target itself is due Dec 31.
    q3          NUMERIC,
    due_date    DATE,
    done        BOOLEAN NOT NULL DEFAULT FALSE,  -- only used when target is NULL
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS company_goals_year ON company_goals (year);
ALTER TABLE company_goals ENABLE ROW LEVEL SECURITY;
