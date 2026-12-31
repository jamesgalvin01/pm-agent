"""
project_schedule.py: a project's working schedule, kept live on its page.

Baseline dates are rules counted from one Commencement Date, so moving that date
moves the whole baseline. Everything else is worked out on each page load from
what has been entered: actual dates, % complete, revised finishes and deliveries.

  schedules        one row per project: Commencement Date, contract days, damages per day
  schedule_items   kind = activity   work, with baseline, progress and links
                          milestone  finishes when the last activity in its phase does
                          delivery   material that an activity waits for (links: ["feeds", code])
                          date       a dated contract obligation
                          clock      an obligation that starts when something happens
                          point      an open question to settle

A date rule is {"m": months, "d": days} from the Commencement Date, or
{"m": a, "mid": b, "d": days} for halfway between month a and month b.
Links are ["with", code] (moves by the same slip) or ["after", code] (starts the day after).

A project with no row in `schedules` shows nothing. Routes live in dashboard.py.
"""
import calendar
import html
import json
from datetime import date, timedelta
from urllib.parse import urlencode

import register as reg
from db import get_connection

esc = html.escape
SHOWN = 5       # rows per group before "Show more" on the first tab
SOON = 21       # days ahead that count as "coming up"
TIGHT = 14      # days of float under which a delivery is tight
EDITABLE = ("activity", "milestone", "delivery", "date", "point")
DATE_FIELDS = {
    "activity": ("actual_start", "actual_finish", "revised_finish"),
    "milestone": ("actual_finish",),
    "delivery": ("approved", "ordered", "expected", "arrived"),
    "date": ("actual_finish",),
    "point": ("actual_finish",),
}
HAPPENED = {"actual_start", "actual_finish", "approved", "ordered", "arrived"}   # can't be in the future

_schema_ready = False


# ============================================================
# DATA
# ============================================================

def ensure_schema() -> None:
    global _schema_ready
    if _schema_ready:
        return
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS schedules (
                project_id INT PRIMARY KEY REFERENCES projects(id),
                commencement DATE NOT NULL,
                contract_days INT,
                damages_per_day NUMERIC,
                updated_at TIMESTAMPTZ DEFAULT NOW()
            )""")
        cur.execute("""
            CREATE TABLE IF NOT EXISTS schedule_items (
                id SERIAL PRIMARY KEY,
                project_id INT NOT NULL REFERENCES schedules(project_id),
                kind TEXT NOT NULL,
                code TEXT NOT NULL,
                sort INT NOT NULL,
                phase TEXT,
                name TEXT NOT NULL,
                who TEXT,
                basis TEXT,
                note TEXT,
                links JSONB NOT NULL DEFAULT '[]',
                start_rule JSONB,
                finish_rule JSONB,
                base_start DATE,
                base_finish DATE,
                pct INT NOT NULL DEFAULT 0,
                actual_start DATE,
                actual_finish DATE,
                revised_finish DATE,
                lead_weeks NUMERIC,
                approved DATE,
                ordered DATE,
                expected DATE,
                arrived DATE,
                updated_at TIMESTAMPTZ DEFAULT NOW(),
                UNIQUE (project_id, code)
            )""")
        for t in ("schedules", "schedule_items"):
            cur.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        conn.commit()
        _schema_ready = True
    finally:
        cur.close()
        conn.close()


def load(project_id: int):
    """The project's schedule with every date worked out as of today, or None if it has none."""
    ensure_schema()
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM schedules WHERE project_id = %s", (project_id,))
        head = reg._rows(cur)
        if not head:
            return None
        cur.execute("SELECT * FROM schedule_items WHERE project_id = %s ORDER BY sort, id", (project_id,))
        items = reg._rows(cur)
    finally:
        cur.close()
        conn.close()
    return compute(head[0], items, reg.today())


def _date(value):
    value = (value or "").strip()
    return date.fromisoformat(value) if value else None


def save_item(project_id: int, item_id: int, form: dict) -> str:
    """Save one row's form. Returns an error to show, or '' when saved."""
    ensure_schema()
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM schedule_items WHERE id = %s AND project_id = %s", (item_id, project_id))
        found = reg._rows(cur)
        if not found or found[0]["kind"] not in EDITABLE:
            return "That line is no longer on the schedule."
        it = found[0]
        fields = list(DATE_FIELDS[it["kind"]])
        if it["kind"] == "activity" and not it["start_rule"]:
            fields += ["base_start", "base_finish"]
        try:
            new = {f: _date(form.get(f)) for f in fields}
            if it["kind"] == "activity":
                new["pct"] = min(100, max(0, round(float(form.get("pct") or 0))))
            if it["kind"] == "delivery":
                weeks = (form.get("lead_weeks") or "").strip()
                new["lead_weeks"] = float(weeks) if weeks else None
                if weeks and not 0 <= new["lead_weeks"] <= 260:
                    return "Lead time should be a number of weeks."
        except (ValueError, OverflowError):
            return "One of those dates or numbers wasn't readable. Nothing was saved."
        if any(new[f] and new[f] > reg.today() for f in HAPPENED & new.keys()):
            return ("That date hasn't happened yet. Use the revised finish or the supplier's arrival date "
                    "for a future date.")
        start, finish = new.get("actual_start"), new.get("actual_finish")
        if start and finish and finish < start:
            return "The actual finish is before the actual start."
        if "base_start" in new and bool(new["base_start"]) != bool(new["base_finish"]):
            return "Enter both the planned start and the planned finish."
        if new.get("base_start") and new["base_finish"] < new["base_start"]:
            return "The planned finish is before the planned start."
        if it["kind"] == "activity" and finish:
            new["pct"] = 100
        cur.execute("UPDATE schedule_items SET " + ", ".join(f"{f} = %s" for f in new)
                    + ", updated_at = NOW() WHERE id = %s", (*new.values(), item_id))
        conn.commit()
        return ""
    finally:
        cur.close()
        conn.close()


def save_commencement(project_id: int, value: str) -> str:
    ensure_schema()
    try:
        day = _date(value)
    except ValueError:
        day = None
    if not day:
        return "Pick a Commencement Date."
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE schedules SET commencement = %s, updated_at = NOW() WHERE project_id = %s",
                    (day, project_id))
        conn.commit()
        return ""
    finally:
        cur.close()
        conn.close()


# ============================================================
# THE DATES
# ============================================================

def add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def from_rule(rule, start: date):
    if not rule:
        return None
    if isinstance(rule, str):
        rule = json.loads(rule)
    day = add_months(start, rule.get("m", 0))
    if "mid" in rule:
        # halves round up, as they do in a spreadsheet
        day += timedelta(days=((add_months(start, rule["mid"]) - day).days + 1) // 2)
    return day + timedelta(days=rule.get("d", 0))


def compute(head: dict, items: list, today: date) -> dict:
    """Fill in each row's baseline, forecast, days late and status. Links must point to earlier rows."""
    start = head["commencement"]
    by = {i["code"]: i for i in items}
    for i in items:
        if isinstance(i["links"], str):
            i["links"] = json.loads(i["links"])
        i["bs"] = from_rule(i["start_rule"], start) or i["base_start"]
        i["bf"] = from_rule(i["finish_rule"], start) or i["base_finish"]

    deliveries = [i for i in items if i["kind"] == "delivery"]
    feeds = {}
    for d in deliveries:
        d["feeds"] = next((c for k, c in d["links"] if k == "feeds"), None)
        d["due_in"] = d["arrived"] or d["expected"] or (
            d["ordered"] + timedelta(days=round(float(d["lead_weeks"]) * 7))
            if d["ordered"] and d["lead_weeks"] is not None else None)
        feeds[d["feeds"]] = d

    work = [i for i in items if i["kind"] in ("activity", "milestone")]
    for n, i in enumerate(work):
        if i["kind"] == "milestone":
            part = [p for p in work[:n] if p["phase"] == i["phase"] and p["kind"] == "activity" and p["bf"]]
            i["ready"] = i["bs"] = i["bf"]
            i["ff"] = i["actual_finish"] or max((p["ff"] for p in part), default=i["bf"])
            i["fs"] = i["ff"]
            size = sum((p["bf"] - p["bs"]).days + 1 for p in part)
            i["pct"] = 100 if i["actual_finish"] else (
                sum(((p["bf"] - p["bs"]).days + 1) * p["pct"] for p in part) / size if size else 0)
        elif not i["bf"]:
            i["ready"] = i["fs"] = i["ff"] = None
        else:
            linked = [(k, by[c]) for k, c in i["links"] if c in by]
            slip = max([0] + [p["late"] for k, p in linked if k == "with"])
            i["ready"] = max([i["bs"] + timedelta(days=slip)]
                             + [p["ff"] + timedelta(days=1) for k, p in linked if k == "after" and p["ff"]])
            due_in = (feeds.get(i["code"]) or {}).get("due_in")
            i["fs"] = i["actual_start"] or max(d for d in (i["ready"], today, due_in) if d)
            i["ff"] = i["actual_finish"] or i["revised_finish"] or max(i["fs"] + (i["bf"] - i["bs"]), today)
        i["late"] = (i["ff"] - i["bf"]).days if i["bf"] and i["ff"] else 0
        i["status"] = ("Complete" if i["actual_finish"] else "No date yet" if not i["bf"]
                       else "Late" if i["late"] > 0 else "In progress" if i["actual_start"] or i["pct"] > 0
                       else "Coming up" if i["fs"] <= today + timedelta(days=SOON) else "Later")

    for d in deliveries:
        d["needed"] = by[d["feeds"]]["ready"] if d["feeds"] in by else None
        d["float"] = (d["needed"] - d["due_in"]).days if d["needed"] and d["due_in"] else None
        d["order_by"] = (d["needed"] - timedelta(days=round(float(d["lead_weeks"]) * 7))
                         if d["needed"] and d["lead_weeks"] is not None else None)
        d["status"] = ("Arrived" if d["arrived"] else "Needs dates" if d["float"] is None
                       else "Holding up work" if d["float"] < 0 else "Tight" if d["float"] < TIGHT else "On track")

    for i in items:
        if i["kind"] == "date":
            left = (i["bf"] - today).days if i["bf"] else None
            i["days_left"] = left
            i["status"] = ("Done" if i["actual_finish"] else "No date yet" if left is None
                           else "Past due" if left < 0 else "Due today" if left == 0
                           else "Coming up" if left <= SOON else "Later")
        elif i["kind"] == "point":
            i["status"] = "Settled" if i["actual_finish"] else "Open"

    miles = [i for i in work if i["kind"] == "milestone"]
    finish = miles[-1]["ff"] if miles else max((i["ff"] for i in work if i["ff"]), default=None)
    deadline = start + timedelta(days=head["contract_days"]) if head["contract_days"] else None
    past = max(0, (finish - deadline).days) if finish and deadline else 0
    return {"head": head, "today": today, "items": items, "work": work, "deliveries": deliveries,
            "dates": [i for i in items if i["kind"] == "date"], "clocks": [i for i in items if i["kind"] == "clock"],
            "points": [i for i in items if i["kind"] == "point"], "miles": miles,
            "finish": finish, "deadline": deadline, "past": past}


# ============================================================
# THE PAGE SECTION
# ============================================================

VIEWS = ("now", "phases", "deliveries", "dates", "points")
TONE = {"Late": "bad", "Holding up work": "bad", "Past due": "bad", "Due today": "bad",
        "Complete": "good", "Arrived": "good", "On track": "good", "Done": "good", "Settled": "good",
        "In progress": "live", "Coming up": "soon", "Needs dates": "soon", "Tight": "soon", "No date yet": "soon"}


def _day(d) -> str:
    if not d:
        return ""
    return d.strftime("%b %-d") if d.year == reg.today().year else d.strftime("%b %-d, %Y")


def _days(n: int) -> str:
    return f"{n} day{'' if n == 1 else 's'}"


def _pill(status: str, extra: str = "") -> str:
    return f"<span class='sc-pill {TONE.get(status, '')}'>{esc(status)}{extra}</span>"


def _bar(i: dict, lo: date, hi: date, today: date) -> str:
    """Baseline (thin) under forecast (thick, filled to % complete), with a line for today."""
    if not i["bf"]:
        return "<span class='sc-bar'></span>"
    span = max(1, (hi - lo).days + 1)

    def box(a, b):
        left = min(max((a - lo).days / span * 100, 0), 100)
        right = min(max(((b - lo).days + 1) / span * 100, 0), 100)
        return f"left:{left:.2f}%;width:{max(right - left, 0.8):.2f}%"
    line = (f"<i class='sc-now' style='left:{(today - lo).days / span * 100:.2f}%'></i>" if lo <= today <= hi else "")
    return (f"<span class='sc-bar' aria-hidden='true'><i class='sc-base' style='{box(i['bs'], i['bf'])}'></i>"
            f"<i class='sc-fc {TONE.get(i['status'], '')}' style='{box(i['fs'], i['ff'])}'>"
            f"<b style='width:{i['pct']:.0f}%'></b></i>{line}</span>")


def _input(label: str, name: str, value, kind: str = "date", extra: str = "") -> str:
    v = value.isoformat() if hasattr(value, "isoformat") else "" if value is None else f"{float(value):g}"
    return f"<label>{label}<input type='{kind}' name='{name}' value='{v}' {extra}></label>"


def _row(pid: int, view: str, i: dict, mid: str, right: str, facts: list, inputs: str, bar: str = "") -> str:
    facts = "".join(f"<p>{f}</p>" for f in facts if f)
    form = (f"<form method='post' action='/projects/{pid}/schedule/{i['id']}'><input type='hidden' name='sched' value='{view}'>"
            f"{inputs}<button type='submit'>Save</button></form>") if inputs else ""
    return f"""
        <details class='sc-i'><summary><span class='sc-nm'>{esc(i["name"])}<small>{mid}</small></span>{bar}
            <span class='sc-r'>{right}</span></summary><div class='sc-d'>{facts}{form}</div></details>"""


def _work_row(s: dict, pid: int, view: str, i: dict, lo: date, hi: date) -> str:
    who = esc(i["who"] or "")
    if i["bf"]:
        when = _day(i["ff"]) if i["fs"] == i["ff"] else f"{_day(i['fs'])} to {_day(i['ff'])}"
        base = f"Baseline: {_day(i['bs'])} to {_day(i['bf'])}" if i["bs"] != i["bf"] else f"Baseline: {_day(i['bf'])}"
    else:
        when, base = "no dates yet", ""
    if 0 < i["pct"] < 100:
        when += f", {i['pct']:.0f}% done"
    names = {w["code"]: w["name"] for w in s["work"]}
    links = [f"{'Moves with' if k == 'with' else 'Starts after'} {esc(names.get(c, c))}" for k, c in i["links"]]
    inputs = ""
    if i["kind"] == "activity":
        if not i["start_rule"]:
            inputs += _input("Planned start", "base_start", i["base_start"]) + _input("Planned finish", "base_finish", i["base_finish"])
        inputs += (_input("Actual start", "actual_start", i["actual_start"])
                   + _input("% complete", "pct", i["pct"], "number", "min='0' max='100' step='1'")
                   + _input("Revised finish", "revised_finish", i["revised_finish"]))
    inputs += _input("Actual finish", "actual_finish", i["actual_finish"])
    late = f", {_days(i['late'])}" if i["late"] > 0 and i["status"] == "Late" else ""
    basis = f"Dates: {esc(i['basis'])}" if i["basis"] else ""
    return _row(pid, view, i, f"{who}, {when}", _pill(i["status"], late),
                [base, "; ".join(links), basis, esc(i["note"] or "")], inputs, _bar(i, lo, hi, s["today"]))


def _delivery_row(s: dict, pid: int, view: str, d: dict) -> str:
    mid = f"needed {_day(d['needed'])}" if d["needed"] else "no date needed yet"
    if d["arrived"]:
        mid += f", arrived {_day(d['arrived'])}"
    elif d["due_in"]:
        mid += f", expected {_day(d['due_in'])}"
    extra = f", {_days(-d['float'])}" if d["status"] == "Holding up work" else ""
    inputs = (_input("Lead time (weeks)", "lead_weeks", d["lead_weeks"], "number", "min='0' max='260' step='any'")
              + _input("PO approved", "approved", d["approved"]) + _input("Ordered", "ordered", d["ordered"])
              + _input("Supplier's arrival date", "expected", d["expected"]) + _input("Arrived", "arrived", d["arrived"]))
    work = next((w["name"] for w in s["work"] if w["code"] == d["feeds"]), "")
    return _row(pid, view, d, mid, _pill(d["status"], extra),
                [f"For: {esc(work)}" if work else "", f"Order by {_day(d['order_by'])}" if d["order_by"] else "",
                 esc(d["note"] or "")], inputs)


def _date_row(pid: int, view: str, i: dict) -> str:
    n = i["days_left"]
    late = f", {_days(-n)}" if i["status"] == "Past due" else ""
    done = f", done {_day(i['actual_finish'])}" if i["actual_finish"] else ""
    return _row(pid, view, i, f"{esc(i['who'] or '')}, due {_day(i['bf'])}{done}", _pill(i["status"], late),
                [esc(i["basis"] or ""), esc(i["note"] or "")], _input("Done on", "actual_finish", i["actual_finish"]))


def _point_row(pid: int, view: str, i: dict) -> str:
    return _row(pid, view, i, f"To settle: {esc(i['who'] or '')}", _pill(i["status"]),
                [esc(i["note"] or ""), f"Schedule for now: {esc(i['basis'])}" if i["basis"] else ""],
                _input("Settled on", "actual_finish", i["actual_finish"]))


def _phases(s: dict, pid: int, view: str) -> str:
    dated = [i for i in s["work"] if i["bf"]]
    lo, hi = min(i["bs"] for i in dated), max(max(i["ff"], i["bf"]) for i in dated)
    out, names = "", list(dict.fromkeys(i["phase"] for i in s["work"]))
    for name in names:
        part = [i for i in s["work"] if i["phase"] == name]
        mile = next((i for i in part if i["kind"] == "milestone"), None)
        have = [i for i in part if i["bf"]]
        a = min((i["bs"] for i in have), default=lo)
        b = max((max(i["ff"], i["bf"]) for i in have), default=hi)
        rows = "".join(_work_row(s, pid, view, i, a, b) for i in part)
        if mile:
            whole = {**mile, "bs": a, "fs": min(i["fs"] for i in have)}
            late = f", {_days(mile['late'])}" if mile["late"] > 0 else ""
            info = f"{mile['pct']:.0f}% done, finishes {_day(mile['ff'])}"
            bar, right = _bar(whole, lo, hi, s["today"]), _pill(mile["status"], late)
        else:
            info, bar, right = f"{len(part)} line{'' if len(part) == 1 else 's'}", "<span class='sc-bar'></span>", ""
        out += f"""
        <details class='sc-ph'><summary><span class='sc-nm'>{esc(name or "Other")}<small>{info}</small></span>{bar}
            <span class='sc-r'>{right}</span></summary>{rows}</details>"""
    return out


def render(s: dict, pid: int, view: str = "now", saved: bool = False, err: str = "", was: str = "") -> str:
    """The Schedule box for the project page. '' when the project has no schedule."""
    if not s:
        return ""
    view = view if view in VIEWS else "now"
    head = s["head"]

    now = [i for i in s["work"] if i["kind"] == "activity" and i["status"] in ("Late", "In progress", "Coming up")
           and i["fs"] <= s["today"] + timedelta(days=SOON)]
    now.sort(key=lambda i: (i["fs"], i["sort"]))
    urgent = [d for d in s["deliveries"] if d["status"] in ("Needs dates", "Holding up work", "Tight")
              and d["needed"] and d["needed"] <= s["today"] + timedelta(days=SOON)]
    due = [d for d in s["dates"] if d["status"] in ("Past due", "Due today", "Coming up")]
    open_points = [p for p in s["points"] if p["status"] == "Open"]
    waiting = [d for d in s["deliveries"] if d["status"] == "Needs dates"]
    late = [i for i in s["work"] if i["kind"] == "activity" and i["status"] == "Late"]

    def group(title, rows):
        """A titled run of rows; past the first few they fold away, so the task list stays in reach."""
        if not rows:
            return ""
        more = rows[SHOWN:]
        return f"<div class='pj-g'>{title}</div>" + "".join(rows[:SHOWN]) + (
            f"<details class='sc-more'><summary>Show {len(more)} more</summary>{''.join(more)}</details>" if more else "")

    if view == "phases":
        body = _phases(s, pid, view)
    elif view == "deliveries":
        body = "".join(_delivery_row(s, pid, view, d) for d in s["deliveries"])
    elif view == "dates":
        body = "".join(_date_row(pid, view, i) for i in s["dates"]) + group(
            "Clocks that start when something happens",
            [_row(pid, view, c, esc(c["who"] or ""), "", [esc(c["basis"] or ""), esc(c["note"] or "")], "")
             for c in s["clocks"]])
    elif view == "points":
        body = "".join(_point_row(pid, view, p) for p in s["points"])
    else:
        lo = min((min(i["fs"], i["bs"]) for i in now), default=s["today"])
        hi = max((max(i["ff"], i["bf"]) for i in now), default=s["today"])
        body = (group("Contract dates", [_date_row(pid, view, i) for i in due])
                + group("Work", [_work_row(s, pid, view, i, min(lo, s["today"]), hi) for i in now])
                + group("Materials this work needs", [_delivery_row(s, pid, view, d) for d in urgent]))
    if view in ("now", "phases") and body:
        body = ("<p class='sc-note sc-key'>Thick bar: forecast. Thin bar: baseline. White line: today. "
                "Tap a line to update it.</p>") + body
    body = body or "<div class='pj-none'>Nothing here right now.</div>"

    def tab(key, label):
        on = " active" if key == view else ""
        q = urlencode({"sched": key})
        return f"<a class='filter-btn{on}' href='/projects/{pid}?{q}#schedule'>{label}</a>"

    note = ""
    if err:
        note = f"<div class='sc-err'>{esc(err)}</div>"
    elif saved:
        moved = ""
        try:
            before = date.fromisoformat(was) if was else None
        except ValueError:
            before = None
        if before and s["finish"] and before != s["finish"]:
            n = (s["finish"] - before).days
            moved = f" Forecast completion moved {_days(abs(n))} {'later' if n > 0 else 'earlier'}, to {_day(s['finish'])}."
        note = f"<div class='pj-ok sc-ok'>Saved.{moved}</div>"

    damages = float(head["damages_per_day"] or 0) * s["past"]
    past = f"<span><b class='{'late' if s['past'] else ''}'>{_days(s['past'])}</b>Past the deadline</span>" if s["deadline"] else ""
    money = f"<p class='sc-note'>Possible damages at that finish: ${damages:,.0f}, before any extensions.</p>" if damages else ""
    return f"""
    <section class='pj-box sc' id='schedule'>
        <div class='sc-top'><h2>Schedule</h2>
            <details class='sc-set'><summary>Commencement Date: {_day(head["commencement"])}</summary>
                <form method='post' action='/projects/{pid}/schedule'><input type='hidden' name='sched' value='{view}'>
                    {_input("Commencement Date", "commencement", head["commencement"])}<button type='submit'>Save</button>
                    <small>Every baseline date moves with it.</small></form></details></div>
        {note}
        <div class='sc-k'><span><b>{_day(s["finish"])}</b>Forecast completion</span>
            {f"<span><b>{_day(s['deadline'])}</b>Contract deadline</span>" if s["deadline"] else ""}{past}
            <span><b class='{"late" if late else ""}'>{len(late)}</b>Activities running late</span></div>
        {money}
        <div class='filters sc-tabs'>{tab("now", f"Next {SOON // 7} weeks")}{tab("phases", "All phases")}
            {tab("deliveries", f"Deliveries ({len(waiting)} need dates)" if waiting else "Deliveries")}{tab("dates", "Contract dates")}
            {tab("points", f"Open points ({len(open_points)})")}</div>
        {body}
    </section>"""


CSS = """
        .sc-top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 6px 16px; padding: 14px 18px 0; }
        .sc-top h2 { margin: 0; font-size: 16px; font-weight: 600; color: #FFFFFF; }
        .sc-set { font-size: 13px; color: #CBC7F0; }
        .sc-set summary { cursor: pointer; min-height: 28px; }
        .sc-set small { color: #ABA6DD; }
        .sc-k { display: flex; flex-wrap: wrap; gap: 8px 32px; padding: 12px 18px 4px; }
        .sc-k span { font-size: 13px; color: #ABA6DD; }
        .sc-k b { display: block; font-size: 21px; font-weight: 600; line-height: 1.25; color: #FFFFFF; }
        .sc-k b.late { color: #FF9FCC; }
        .sc-note { margin: 4px 18px 0; font-size: 13px; color: #ABA6DD; }
        .sc-key { margin: 0 18px 12px; font-size: 12.5px; }
        .sc-more > summary { padding: 12px 18px; border-top: 1px solid #352F78; text-align: center; font-size: 13px; color: #FF9FCC;
            cursor: pointer; list-style: none; }
        .sc-more[open] > summary { display: none; }
        .sc-tabs { padding: 14px 18px 0; margin-bottom: 14px; }
        .sc-ok, .sc-err { margin: 12px 18px 0; }
        .sc-err { background: rgba(255,92,138,0.14); color: #FF9FCC; border-radius: 10px; padding: 10px 14px; font-size: 14px; }
        .sc-i, .sc-ph { border-top: 1px solid #352F78; }
        .sc-i summary, .sc-ph > summary { display: grid; grid-template-columns: minmax(0,1.5fr) minmax(0,1fr) 170px; align-items: center;
            gap: 16px; padding: 10px 18px; cursor: pointer; list-style: none; }
        .sc summary::-webkit-details-marker { display: none; }
        .sc-i summary:hover, .sc-ph > summary:hover { background: #2A2468; }
        .sc-i summary > .sc-nm:nth-last-child(2) { grid-column: 1 / 3; }
        .sc-nm { font-size: 14px; line-height: 1.4; color: #F3F1FF; min-width: 0; overflow-wrap: anywhere; }
        .sc-nm small { display: block; font-size: 12.5px; color: #ABA6DD; }
        .sc-ph > summary .sc-nm { font-weight: 600; }
        .sc-ph > summary .sc-nm small { font-weight: 400; }
        .sc-ph .sc-i { background: #1E1950; }
        .sc-ph .sc-i summary { padding-left: 34px; }
        .sc-r { text-align: right; }
        .sc-pill { display: inline-block; padding: 3px 10px; border-radius: 8px; font-size: 12px; background: #352F78; color: #CBC7F0; }
        .sc-pill.bad { background: rgba(255,92,138,0.18); color: #FF9FCC; }
        .sc-pill.good { background: rgba(43,212,160,0.14); color: #2bd4a0; }
        .sc-pill.live { background: rgba(79,209,232,0.16); color: #7FE0F0; }
        .sc-pill.soon { background: rgba(245,166,35,0.16); color: #FFC766; }
        .sc-bar { position: relative; display: block; height: 18px; }
        .sc-bar i { position: absolute; }
        .sc-base { bottom: 0; height: 3px; border-radius: 2px; background: #7A73C4; }
        .sc-fc { top: 1px; height: 10px; border-radius: 4px; background: #5C54A8; overflow: hidden; }
        .sc-fc.bad { background: #A33A68; }
        .sc-fc.good, .sc-fc.good b { background: #2bd4a0; }
        .sc-fc b { display: block; height: 100%; background: #4FD1E8; }
        .sc-now { top: -3px; bottom: -3px; width: 2px; background: #FFFFFF; opacity: .75; }
        .sc-d { padding: 0 18px 14px; font-size: 13px; line-height: 1.5; color: #CBC7F0; }
        .sc-ph .sc-d { padding-left: 34px; }
        .sc-d p { margin: 0 0 4px; }
        .sc form { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 10px; margin-top: 10px; }
        .sc label { font-size: 12px; color: #ABA6DD; }
        .sc input:not([type=hidden]) { display: block; width: 150px; min-height: 40px; margin-top: 4px; padding: 8px 10px; font-family: inherit; font-size: 14px;
            color: #F3F1FF; background: #14113A; border: 1px solid #4A4396; border-radius: 8px; color-scheme: dark; }
        .sc form button { min-height: 40px; padding: 0 18px; border: none; border-radius: 8px; background: #A83CC4; color: #FFFFFF;
            font-family: inherit; font-size: 14px; font-weight: 500; cursor: pointer; }
        @media (max-width: 760px) {
            .sc-i summary, .sc-ph > summary { grid-template-columns: minmax(0,1fr) auto; gap: 6px 12px; }
            .sc-i summary > .sc-nm:nth-last-child(2) { grid-column: auto; }
            .sc .sc-bar { grid-column: 1 / 3; grid-row: 2; }
            .sc-r { max-width: 130px; }
            .sc label { flex: 1 1 130px; }
            .sc input:not([type=hidden]) { width: 100%; min-height: 44px; font-size: 16px; }
            .sc form button { min-height: 44px; flex: 1 1 100%; }
        }
"""
