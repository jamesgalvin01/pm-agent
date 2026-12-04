"""
Seed the SOUNDBATH trackers (project 5):

  1. "SOUNDBATH Weekly Tracker — Lorraine handoff"  Lorraine's tracker as handed off (Dec 1, 2026), unchanged.
  2. "SOUNDBATH Combined Tracker"                    the same cards plus the project's open Rowan tasks:
       - a task that is already on Lorraine's tracker is LINKED to that item (no duplicate line);
       - a task that isn't goes onto the card it belongs to, marked "from Rowan tasks";
       - tasks with no matching card go on "Other open items (Rowan tasks)".
     Ticking a linked item completes the Rowan task, and completing the task elsewhere ticks the item.

Usage:
  python3 data/seed_soundbath_tracker.py --sql > /tmp/seed.sql   # print SQL (what was run via Supabase)
  python3 data/seed_soundbath_tracker.py --run                   # execute with db.get_connection()
Refuses to run if a tracker with either name already exists for the project.
"""
import os
import sys
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("handoff", os.path.join(HERE, "soundbath_handoff_2026_12_01.py"))
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)

PROJECT_ID = 5
HANDOFF_NAME = "SOUNDBATH Weekly Tracker — Lorraine handoff"
COMBINED_NAME = "SOUNDBATH Combined Tracker"
OTHER_CARD = "Other open items (Rowan tasks)"

# Open SOUNDBATH tasks as of Dec 4, 2026 -> where they go on the Combined tracker.
# ("link", card title, item text prefix): same item already on Lorraine's tracker.
# ("add", card title, owe): new line on that card.
TASK_MERGE = {
    3777: ("link", "Structural – third bid & decision (internal)", "Subhash: scope gaps vs McNamara"),
    3778: ("link", "Structural – third bid & decision (internal)", "James: rewrite the structural RFP"),
    3782: ("link", "UES (geotech)", "UES: reply to Dan's Nov 9 request"),
    3784: ("link", "Floor finish candidates (polished concrete / microcement / porcelain)", "James: send a list of local floor-finish"),
    3857: ("link", "Floor finish candidates (polished concrete / microcement / porcelain)", "James: send a list of local floor-finish"),
    3868: ("link", "SOUNDBATH 01, LLC – lease positions & Work Letter (internal)", "James: updated pending-items list"),
    3888: ("link", "Oak Row Equities (landlord)", "Landlord: send Jose's mezzanine reactions"),
    3890: ("link", "MKDA (Architect of Record)", "Jarad: final proposal based on AOR matrix"),
    3813: ("add", "SOUNDBATH 01, LLC – lease positions & Work Letter (internal)", "we"),
    3864: ("add", "SOUNDBATH 01, LLC – lease positions & Work Letter (internal)", "we"),
    3886: ("add", "Oak Row Equities (landlord)", "we"),
    3887: ("add", "Oak Row Equities (landlord)", "we"),
    3758: ("add", "UES (geotech)", "they"),
    3863: ("add", "UES (geotech)", "we"),
    3829: ("add", "Floor finish candidates (polished concrete / microcement / porcelain)", "we"),
    3867: ("add", "MKDA (Architect of Record)", "we"),
    3889: ("add", "SOCOTEC US", "we"),
    3891: ("add", "All RFPs – reconcile to the latest test fit (internal)", "we"),
    3892: ("add", OTHER_CARD, "we"),
    3893: ("add", OTHER_CARD, "they"),
    3894: ("add", OTHER_CARD, "they"),
}

# Task text + due date as they stood in Rowan (description, due) — used for the new lines.
TASKS = {
    3813: ("Email from Subhash on the weekend to MKDA, polished concrete finishers list, work letter schedules by Thursday", "2026-11-10"),
    3864: ("Work Letter – Subhash last 4 pages, update the work letter, MEP platform cross section", "2026-11-20"),
    3886: ("Send email to Dan and Chrys; request responses by Thursday", "2026-12-01"),
    3887: ("Set up review call; copy David; responses due Thu–Fri", "2026-12-03"),
    3758: ("Ask UES for updated geotech report (waiting on Angel – UES) — note: Lorraine's card shows James sent the Final UES Geotechnical Report to the team Nov 30", "2026-11-19"),
    3863: ("Reissue geotech proposal made out to Soundbath, not Oak Row", "2026-11-26"),
    3829: ("Reply to Vishal on tile cost feasibility within the $700/ft budget", "2026-11-20"),
    3867: ("Brett: mezzanine cut section", "2026-11-26"),
    3889: ("Follow up on Life Safety and Code Analysis items", "2026-12-08"),
    3891: ("Chase down outstanding RFPs for Soundbath", "2026-12-08"),
    3892: ("Review design deck with Vishal to identify VE opportunities", "2026-12-08"),
    3893: ("Vishal to connect James with Adam Mopsick", "2026-12-08"),
    3894: ("Vishal to have budget conversation with Nathan", "2026-12-08"),
}


def q(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, int):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def arr(ids):
    return "ARRAY[" + ",".join(str(i) for i in ids) + "]::int[]" if ids else "'{}'::int[]"


def build_sql() -> str:
    out = ["BEGIN;",
           f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM trackers WHERE project_id = {PROJECT_ID} AND name IN "
           f"({q(HANDOFF_NAME)}, {q(COMBINED_NAME)})) THEN RAISE EXCEPTION 'SOUNDBATH trackers already seeded'; "
           f"END IF; END $$;"]

    # validate merge map against the data
    titles = {c["title"]: c for c in H.CARDS}
    links = {}  # (card title, item index) -> [task ids]
    for tid, spec_ in TASK_MERGE.items():
        if spec_[0] == "link":
            card = titles[spec_[1]]
            idx = [n for n, it in enumerate(card["items"]) if it[2].startswith(spec_[2])]
            assert len(idx) == 1, (tid, spec_, idx)
            links.setdefault((spec_[1], idx[0]), []).append(tid)
        else:
            assert spec_[1] in titles or spec_[1] == OTHER_CARD, (tid, spec_)

    for kind, name, notes in (
        ("handoff", HANDOFF_NAME, "Lorraine's weekly tracker as she handed it off (week of Nov 30; last refresh Dec 1, 6:30 AM). "
                                  "The PDF export ends after 3 of the 9 Workstream cards."),
        ("combined", COMBINED_NAME, "Lorraine's handoff plus the project's open Rowan tasks. Ticking an item linked to a "
                                    "Rowan task completes the task; completing the task elsewhere ticks the item."),
    ):
        out.append(f"""WITH t AS (INSERT INTO trackers (project_id, name, kind, source, source_url, as_of, notes)
            VALUES ({PROJECT_ID}, {q(name)}, {q(kind)}, {q(H.SOURCE)}, {q(H.SOURCE_URL)}, {q(H.AS_OF)}, {q(notes)}) RETURNING id)
            SELECT 1 FROM t;""")
        tsel = f"(SELECT id FROM trackers WHERE project_id = {PROJECT_ID} AND name = {q(name)})"
        cards = list(H.CARDS)
        if kind == "combined":
            cards = cards + [dict(section="Workstream", discipline="", title=OTHER_CARD, status="In progress",
                                  priority="Medium", people="James · Vishal", due=None, contacts="",
                                  notes="Open SOUNDBATH tasks in Rowan with no matching card on Lorraine's tracker.",
                                  items=[])]
        for sort, c in enumerate(cards):
            out.append(f"""INSERT INTO tracker_cards (tracker_id, section, discipline, title, status, priority, people,
                due_date, follow_up, contacts, notes, sort) VALUES ({tsel}, {q(c['section'])}, {q(c['discipline'])},
                {q(c['title'])}, {q(c['status'])}, {q(c['priority'])}, {q(c['people'])}, {q(c['due'])},
                {q(bool(c.get('follow_up')))}, {q(c['contacts'])}, {q(c['notes'])}, {sort});""")
            csel = f"(SELECT id FROM tracker_cards WHERE tracker_id = {tsel} AND title = {q(c['title'])})"
            rows = []
            for n, (owe, done, text) in enumerate(c["items"]):
                tids = links.get((c["title"], n), []) if kind == "combined" else []
                rows.append(f"({csel}, {q(text)}, {q(owe)}, {q(done)}, {'NOW()' if done else 'NULL'}, NULL, "
                            f"{arr(tids)}, 'tracker', {n})")
            if kind == "combined":
                extra = [tid for tid, s in TASK_MERGE.items() if s[0] == "add" and s[1] == c["title"]]
                for k, tid in enumerate(sorted(extra, key=lambda x: TASKS[x][1])):
                    text, due = TASKS[tid]
                    rows.append(f"({csel}, {q(text)}, {q(TASK_MERGE[tid][2])}, FALSE, NULL, {q(due)}, "
                                f"{arr([tid])}, 'rowan_task', {1000 + k})")
            if rows:
                out.append("INSERT INTO tracker_items (card_id, text, owe, done, done_at, due_date, task_ids, origin, sort) VALUES\n  "
                           + ",\n  ".join(rows) + ";")
    out.append("COMMIT;")
    return "\n".join(out)


if __name__ == "__main__":
    sql = build_sql()
    if "--run" in sys.argv:
        sys.path.insert(0, os.path.dirname(HERE))
        from db import get_connection
        import tracker
        tracker.ensure_schema()
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(sql)
        conn.commit()
        print("Seeded SOUNDBATH trackers.")
    else:
        print(sql)
