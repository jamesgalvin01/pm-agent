"""
goals.py: company goals, by year.

A goal can have a number, a date, both or neither. kind says what the number means:
  reach   get to it; reached once progress is there. Without a number, it's checked off by hand
  build   the same, with a checkpoint each quarter: running totals for Mar 31, Jun 30 and
          Sep 30 as entered (even quarters if left blank), then the full number by Dec 31
  limit   stay at or under it; that only counts as reached once the time is up

The unit comes from how the number is typed: "$1.5M", "20%" or plain "12".
The page is in goals_page.py and the routes are in dashboard.py. Home shows the count.
"""
import os
import re
from datetime import date

import register as reg
from db import get_connection

MIGRATION = os.path.join(os.path.dirname(os.path.abspath(__file__)), "migrations", "20270101_company_goals.sql")
MAX_NUMBER = 1e12
KINDS = ("reach", "build", "limit")
QUARTERS = ("q1", "q2", "q3")
QUARTER_ENDS = ((3, 31), (6, 30), (9, 30), (12, 31))
GONE = {"ok": False, "error": "That goal isn't on the list any more."}

_schema_ready = False


def ensure_schema() -> None:
    global _schema_ready
    if _schema_ready:
        return
    with open(MIGRATION, encoding="utf-8") as f:
        sql = f.read()
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(sql)
        conn.commit()
        _schema_ready = True
    finally:
        cur.close()
        conn.close()


# ============================================================
# READ
# ============================================================

def for_page(year: int = None) -> dict:
    """One year's goals (this year's unless told otherwise), JSON-ready."""
    ensure_schema()
    today = reg.today()
    year = year or today.year
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT DISTINCT year FROM company_goals")
        years = sorted({r[0] for r in cur.fetchall()} | {today.year, year})
        cur.execute("""SELECT id, year, title, kind, unit, target, progress, q1, q2, q3, due_date, done
                         FROM company_goals WHERE year = %s ORDER BY id""", (year,))
        rows = reg._rows(cur)
    finally:
        cur.close()
        conn.close()
    items = [_item(r, today) for r in rows]
    return {"year": year, "years": years, "items": items, "total": len(items),
            "reached": sum(1 for i in items if i["reached"])}


def _item(r: dict, today: date) -> dict:
    target = float(r["target"]) if r["target"] is not None else None
    entered = r["progress"] is not None
    progress = float(r["progress"] or 0)
    limit = r["kind"] == "limit"
    if target is None:
        reached = r["done"]
    elif limit:
        reached = entered and progress <= target and today > (r["due_date"] or date(r["year"], 12, 31))
    else:
        reached = progress >= target
    return {"id": r["id"], "title": r["title"], "kind": r["kind"], "unit": r["unit"], "target": target,
            "progress": progress if entered else None,
            "quarters": [None if r[q] is None else float(r[q]) for q in QUARTERS],
            # rounded down, so it never says 100% early
            "pct": None if target is None else min(100, int(progress * 100 / target)) if target else 100 * (progress > 0),
            "over": limit and progress > target,
            "checkpoints": _checkpoints(r, target, progress, today) if r["kind"] == "build" else [],
            "due": r["due_date"].isoformat() if r["due_date"] else None, "reached": reached,
            "late": bool(r["due_date"] and r["due_date"] < today and not reached and not limit)}


def _checkpoints(r: dict, target: float, progress: float, today: date) -> list:
    """What the running total should be at each quarter-end, and whether it got there: met, missed, next or later."""
    amounts = [target * n / 4 for n in (1, 2, 3)] if r["q1"] is None else [float(r[q]) for q in QUARTERS]
    out, upcoming = [], False
    for (month, day), amount in zip(QUARTER_ENDS, [*amounts, target]):
        end = date(r["year"], month, day)
        state = "met" if progress >= amount else "missed" if end < today else "later" if upcoming else "next"
        upcoming = upcoming or state == "next"
        out.append({"amount": round(amount, 2), "date": end.isoformat(), "state": state})
    return out


# ============================================================
# CHANGES
# ============================================================

def _number(text):
    """'$1.5M' -> (1500000.0, '$'), '20%' -> (20.0, '%'), blank -> (None, ''). ValueError if it isn't a number."""
    text = str(text if text is not None else "").strip()
    if not text:
        return None, ""
    m = re.fullmatch(r"(\$?)\s*(\d[\d,]*(?:\.\d+)?|\.\d+)\s*([km]?)\s*(%?)", text, re.IGNORECASE | re.ASCII)
    if not m or (m[1] and m[4]):
        raise ValueError(text)
    value = round(float(m[2].replace(",", "")) * {"k": 1e3, "m": 1e6}.get(m[3].lower(), 1), 2)
    if value > MAX_NUMBER:
        raise ValueError(text)
    return value, m[1] or m[4]


def _read_form(form: dict):
    """The add/edit form as column values. Returns (values, error)."""
    title = " ".join(str(form.get("title") or "").split())
    if not title:
        return None, "Give the goal a name."
    if len(title) > 200:
        return None, "Keep the goal under 200 characters."
    kind = form.get("kind") or "reach"
    if kind not in KINDS:
        return None, "Pick what kind of goal it is."
    try:
        target, unit = _number(form.get("target"))
        progress, _ = _number(form.get("progress"))
        quarters = [_number(form.get(q))[0] if kind == "build" else None for q in QUARTERS]
    except ValueError as e:
        return None, f"\"{str(e)[:30]}\" isn't a number I can read. Try $1,000,000, 12 or 20%."
    if target is None and kind != "reach":
        return None, "That kind of goal needs a number."
    if target == 0 and kind != "limit":
        return None, "The number to reach has to be more than zero."
    if progress and target is None:
        return None, "Add a number for the goal too, or clear So far."
    if any(q is not None for q in quarters):
        steps = [0, *quarters, target]
        if None in steps:
            return None, "Fill in all three checkpoints, or leave them all blank for even quarters."
        if steps != sorted(steps):
            return None, "Checkpoints are running totals, so each has to be at least the one before, up to the goal's number."
    try:
        due = date.fromisoformat(form["due"]) if form.get("due") else None
    except (TypeError, ValueError):
        return None, "That date wasn't readable."
    try:
        year = int(form.get("year") or reg.today().year)
    except (TypeError, ValueError):
        year = 0
    if not 2000 <= year <= 2100:
        return None, "Enter the year as four digits, like 2027."
    return {"title": title, "kind": kind, "unit": unit, "target": target, "progress": progress,
            **dict(zip(QUARTERS, quarters)), "due_date": due, "year": year}, ""


def _write(sql: str, params: tuple) -> bool:
    ensure_schema()
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        conn.commit()
        return cur.rowcount > 0
    finally:
        cur.close()
        conn.close()


def add(form: dict) -> dict:
    new, err = _read_form(form)
    if err:
        return {"ok": False, "error": err}
    _write(f"INSERT INTO company_goals ({', '.join(new)}) VALUES ({', '.join(['%s'] * len(new))})",
           tuple(new.values()))
    return {"ok": True, "year": new["year"]}


def update(goal_id: int, form: dict) -> dict:
    new, err = _read_form(form)
    if err:
        return {"ok": False, "error": err}
    sets = ", ".join(f"{k} = %s" for k in new)
    if not _write(f"UPDATE company_goals SET {sets}, updated_at = NOW() WHERE id = %s", (*new.values(), goal_id)):
        return GONE
    return {"ok": True, "year": new["year"]}


def set_done(goal_id: int, done: bool) -> dict:
    """Check a goal without a number on or off. One with a number is reached by its progress instead."""
    if not _write("UPDATE company_goals SET done = %s, updated_at = NOW() WHERE id = %s AND target IS NULL",
                  (done, goal_id)):
        return GONE
    return {"ok": True}


def remove(goal_id: int) -> dict:
    return {"ok": True} if _write("DELETE FROM company_goals WHERE id = %s", (goal_id,)) else GONE
