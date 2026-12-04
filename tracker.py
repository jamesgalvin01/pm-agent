"""
tracker.py — project trackers: Lorraine-style weekly trackers inside a project.

A tracker belongs to a project and holds cards (one per firm / workstream),
grouped by section (Lease Items, RFP Items, Workstream) and discipline. Each
card has checklist items marked "we owe" or "they owe".

An item can point at Rowan tasks (task_ids). Ticking such an item completes
those tasks; unticking reopens them; and the page shows a linked task as done
once it is completed anywhere else in Rowan. That is how the "Combined" tracker
keeps Lorraine's handoff and the project's own tasks in one list.

  /trackers?project=<id>                        trackers for a project
  /trackers/{id}                                one tracker (filters: section, owe, show, q)
  /trackers/{id}/items/{item_id}/toggle         tick / untick
  /trackers/{id}/cards/{card_id}/status         card status
  /trackers/{id}/cards/{card_id}/items/add      new item (optionally also a Rowan task)

Routes are in dashboard.py (require_auth, James only); HTML is in tracker_page.py.
"""
from datetime import date

from db import get_connection

CARD_STATUSES = ("Not started", "In progress", "Blocked", "Done")
SECTIONS = ("Lease Items", "RFP Items", "Workstream")
PRIORITY_RANK = {"High": 0, "Medium": 1, "Low": 2}

_schema_ready = False

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS trackers (
    id          SERIAL PRIMARY KEY,
    project_id  INTEGER REFERENCES projects(id),
    name        TEXT NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'tracker',   -- handoff | combined | tracker
    source      TEXT,
    source_url  TEXT,
    as_of       DATE,
    notes       TEXT,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS tracker_cards (
    id          SERIAL PRIMARY KEY,
    tracker_id  INTEGER NOT NULL REFERENCES trackers(id) ON DELETE CASCADE,
    section     TEXT NOT NULL,
    discipline  TEXT NOT NULL DEFAULT '',
    title       TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'Not started',
    priority    TEXT NOT NULL DEFAULT 'Medium',
    people      TEXT,
    due_date    DATE,
    follow_up   BOOLEAN NOT NULL DEFAULT FALSE,
    contacts    TEXT,
    notes       TEXT,
    sort        INTEGER NOT NULL DEFAULT 0,
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS tracker_items (
    id          SERIAL PRIMARY KEY,
    card_id     INTEGER NOT NULL REFERENCES tracker_cards(id) ON DELETE CASCADE,
    text        TEXT NOT NULL,
    owe         TEXT NOT NULL DEFAULT 'we',        -- we | they
    done        BOOLEAN NOT NULL DEFAULT FALSE,
    done_at     TIMESTAMPTZ,
    due_date    DATE,
    task_ids    INTEGER[] NOT NULL DEFAULT '{}',
    origin      TEXT NOT NULL DEFAULT 'tracker',   -- tracker | rowan_task | added
    sort        INTEGER NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS tracker_cards_tracker_idx ON tracker_cards(tracker_id);
CREATE INDEX IF NOT EXISTS tracker_items_card_idx ON tracker_items(card_id);
ALTER TABLE trackers ENABLE ROW LEVEL SECURITY;
ALTER TABLE tracker_cards ENABLE ROW LEVEL SECURITY;
ALTER TABLE tracker_items ENABLE ROW LEVEL SECURITY;
"""


def ensure_schema() -> None:
    global _schema_ready
    if _schema_ready:
        return
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(SCHEMA_SQL)
        conn.commit()
        _schema_ready = True
    finally:
        cur.close()
        conn.close()


def _rows(cur) -> list:
    cols = [c.name for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


# ============================================================
# READS
# ============================================================

def list_trackers(project_id: int = 0) -> list:
    ensure_schema()
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT t.id, t.name, t.kind, t.as_of, t.project_id, p.name AS project,
                   COUNT(i.id) AS items, COUNT(i.id) FILTER (WHERE NOT i.done) AS open_items,
                   COUNT(DISTINCT c.id) AS cards
              FROM trackers t
              LEFT JOIN projects p ON p.id = t.project_id
              LEFT JOIN tracker_cards c ON c.tracker_id = t.id
              LEFT JOIN tracker_items i ON i.card_id = c.id
             WHERE (%s = 0 OR t.project_id = %s)
             GROUP BY t.id, p.name
             ORDER BY p.name, t.kind = 'combined' DESC, t.id""", (project_id, project_id))
        return _rows(cur)
    finally:
        cur.close()
        conn.close()


def project_tracker_count(project_id: int) -> int:
    try:
        return len(list_trackers(project_id))
    except Exception as e:  # never break the Tasks page over this
        print(f"[tracker] count failed: {e}")
        return 0


def get_tracker(tracker_id: int):
    """Tracker + cards + items. A linked item counts as done when all its linked
    Rowan tasks are complete (or when it was ticked here)."""
    ensure_schema()
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""SELECT t.*, p.name AS project FROM trackers t
                       LEFT JOIN projects p ON p.id = t.project_id WHERE t.id = %s""", (tracker_id,))
        rows = _rows(cur)
        if not rows:
            return None
        tracker = rows[0]
        cur.execute("SELECT * FROM tracker_cards WHERE tracker_id = %s ORDER BY sort, id", (tracker_id,))
        cards = _rows(cur)
        cur.execute("""
            SELECT i.*,
                   COALESCE((SELECT bool_and(tk.status = 'complete') FROM tasks tk WHERE tk.id = ANY(i.task_ids)),
                            FALSE) AS tasks_done,
                   (SELECT MIN(tk.due_date) FROM tasks tk WHERE tk.id = ANY(i.task_ids) AND tk.status = 'open')
                       AS task_due
              FROM tracker_items i JOIN tracker_cards c ON c.id = i.card_id
             WHERE c.tracker_id = %s ORDER BY i.sort, i.id""", (tracker_id,))
        items = _rows(cur)
    finally:
        cur.close()
        conn.close()
    by_card = {c["id"]: c for c in cards}
    for c in cards:
        c["items"] = []
    for i in items:
        if i["task_ids"] and i["tasks_done"]:
            i["done"] = True
        i["due"] = i["task_due"] or i["due_date"]
        by_card[i["card_id"]]["items"].append(i)
    tracker["cards"] = cards
    return tracker


def summary(tracker: dict, today: date) -> dict:
    cards = tracker["cards"]
    items = [i for c in cards for i in c["items"]]
    open_items = [i for i in items if not i["done"]]
    return {
        "sections": {s: (sum(1 for c in cards if c["section"] == s),
                         sum(1 for c in cards if c["section"] == s and c["status"] != "Done")) for s in SECTIONS},
        "overdue_cards": sum(1 for c in cards if c["status"] != "Done" and c["due_date"] and c["due_date"] < today),
        "they_owe": sum(1 for i in open_items if i["owe"] == "they"),
        "we_owe": sum(1 for i in open_items if i["owe"] == "we"),
        "follow_ups": sum(1 for c in cards if c["follow_up"] and c["status"] != "Done"),
        "linked": sum(1 for i in items if i["task_ids"]),
        "open": len(open_items),
        "total": len(items),
    }


# ============================================================
# WRITES
# ============================================================

def _card_tracker(cur, card_id: int):
    cur.execute("SELECT tracker_id FROM tracker_cards WHERE id = %s", (card_id,))
    r = cur.fetchone()
    return r[0] if r else None


def toggle_item(tracker_id: int, item_id: int) -> None:
    """Tick or untick. Linked Rowan tasks follow: tick completes them (through
    register.complete_task, so Outlook flags clear too); untick reopens them."""
    import register as reg
    t = get_tracker(tracker_id)
    if not t:
        return
    item = next((i for c in t["cards"] for i in c["items"] if i["id"] == item_id), None)
    if not item:
        return
    new_done = not item["done"]
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE tracker_items SET done = %s, done_at = CASE WHEN %s THEN NOW() END WHERE id = %s",
                    (new_done, new_done, item_id))
        if not new_done and item["task_ids"]:
            cur.execute("""UPDATE tasks SET status = 'open', completed_at = NULL, last_touched_at = NOW()
                            WHERE id = ANY(%s) AND status = 'complete'""", (item["task_ids"],))
        cur.execute("UPDATE trackers SET updated_at = NOW() WHERE id = %s", (tracker_id,))
        conn.commit()
    finally:
        cur.close()
        conn.close()
    if new_done:
        for tid in item["task_ids"] or []:
            try:
                reg.complete_task(tid)
            except Exception as e:
                print(f"[tracker] complete task {tid} failed: {e}")


def set_card_status(tracker_id: int, card_id: int, status: str) -> None:
    if status not in CARD_STATUSES:
        return
    conn = get_connection()
    cur = conn.cursor()
    try:
        if _card_tracker(cur, card_id) != tracker_id:
            return
        cur.execute("UPDATE tracker_cards SET status = %s, updated_at = NOW() WHERE id = %s", (status, card_id))
        conn.commit()
    finally:
        cur.close()
        conn.close()


def add_item(tracker_id: int, card_id: int, text: str, owe: str = "we", due_date=None,
             make_task: bool = False) -> None:
    import register as reg
    text = (text or "").strip()
    if not text:
        return
    owe = owe if owe in ("we", "they") else "we"
    conn = get_connection()
    cur = conn.cursor()
    try:
        if _card_tracker(cur, card_id) != tracker_id:
            return
        cur.execute("SELECT project_id FROM trackers WHERE id = %s", (tracker_id,))
        project_id = cur.fetchone()[0]
        cur.execute("SELECT title FROM tracker_cards WHERE id = %s", (card_id,))
        card_title = cur.fetchone()[0]
    finally:
        cur.close()
        conn.close()
    task_ids = []
    if make_task:
        res = reg.add_task(f"{text} [{card_title}]", project_id=project_id, due_date=due_date or None,
                           ball_in_court="me" if owe == "we" else "waiting",
                           waiting_on=None if owe == "we" else card_title, source="tracker")
        task_ids = [res["id"]]
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM tracker_items WHERE card_id = %s", (card_id,))
        sort = cur.fetchone()[0]
        cur.execute("""INSERT INTO tracker_items (card_id, text, owe, due_date, task_ids, origin, sort)
                       VALUES (%s, %s, %s, %s, %s, 'added', %s)""",
                    (card_id, text, owe, reg.parse_due(due_date) if due_date else None, task_ids, sort))
        cur.execute("UPDATE trackers SET updated_at = NOW() WHERE id = %s", (tracker_id,))
        conn.commit()
    finally:
        cur.close()
        conn.close()
