"""
projects_page.py: the Projects pages.

  /projects            every project, the ones with overdue work first
  /projects?view=all   the master register: every open task, ranked
  /projects/<id>       one project: its schedule, tasks, notes, meetings, files,
                       contract reviews and invoices (0 = tasks with no project)

Queries return plain dicts and the render functions take them, so the layout
can be previewed without a database. Routes live in dashboard.py.
"""
import html
from urllib.parse import quote, urlencode

import register as reg
from command_center import INACTIVE
from db import get_connection

PAGE_SIZE = 12
# Projects that aren't client work; listed in their own section.
OWN_PROJECTS = {"miami coastline", "honey do"}
PINK = "#FF9FCC"

esc = html.escape


# ============================================================
# DATA
# ============================================================

def _select(cur, tables, sql, params=()) -> list:
    """Rows as dicts, or [] when a table hasn't been created yet (features make their own)."""
    for t in tables:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", (t,))
        if not cur.fetchone()[0]:
            return []
    cur.execute(sql, params)
    cols = [c.name for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def list_data() -> list:
    """One dict per project: counts, the top-ranked open task and the last activity date."""
    open_tasks = reg.get_register()
    conn = get_connection()
    cur = conn.cursor()
    try:
        projects = _select(cur, ["projects"], """
            SELECT p.id, p.name, p.goal, p.status,
                   (SELECT MAX(last_touched_at) FROM tasks t WHERE t.project_id = p.id) AS last
              FROM projects p ORDER BY p.name""")
        for table, column in (("project_notes", "created_at"), ("project_files", "created_at"),
                              ("meetings", "started_at")):
            latest = {r["project_id"]: r["last"] for r in _select(cur, [table], f"""
                SELECT project_id, MAX({column}) AS last FROM {table}
                 WHERE project_id IS NOT NULL GROUP BY 1""")}
            for p in projects:
                p["last"] = max((d for d in (p["last"], latest.get(p["id"])) if d), default=None)
    finally:
        cur.close()
        conn.close()
    if any(t["project_id"] is None for t in open_tasks):
        projects.append({"id": 0, "name": "No project", "goal": "Tasks not filed to a project yet",
                         "status": "active", "last": None})
    for p in projects:
        mine = [t for t in open_tasks if (t["project_id"] or 0) == p["id"]]
        p.update(counts(mine), next=mine[0]["description"] if mine else "")
    projects.sort(key=lambda p: (-p["late"], -p["open"]))
    return projects


def counts(tasks: list) -> dict:
    today = reg.today()
    return {"open": len(tasks),
            "late": sum(1 for t in tasks if t["due_date"] and t["due_date"] < today),
            "waiting": sum(1 for t in tasks if t["ball_in_court"] == "waiting")}


def completed(project=None) -> list:
    """Closed tasks, newest first. project: id, 0 for tasks with no project, None for all."""
    where, params = "", []
    if project == 0:
        where = " AND t.project_id IS NULL"
    elif project:
        where, params = " AND t.project_id = %s", [project]
    conn = get_connection()
    cur = conn.cursor()
    try:
        return _select(cur, ["tasks"], f"""
            SELECT t.id, t.description, t.due_date, t.status, p.name AS project, t.project_id,
                   COALESCE(t.ball_in_court, 'me') AS ball_in_court, t.waiting_on,
                   COALESCE(t.blocking, FALSE) AS blocking, t.source_url, t.milestone_id, t.completed_at
              FROM tasks t LEFT JOIN projects p ON p.id = t.project_id
             WHERE t.status = 'complete'{where}
             ORDER BY t.completed_at DESC NULLS LAST, t.id DESC LIMIT 300""", params)
    finally:
        cur.close()
        conn.close()


def _invoice_owner(name: str, projects: list):
    """
    Id of the project an invoice belongs to. The invoice generator has its own
    project names ("Grotto Baths" for "Grotto"), so match when one name starts
    with the other, and only when a single project fits best.
    """
    name = (name or "").strip().lower()
    if not name:
        return None
    hits = [p for p in projects if p["name"] and (name.startswith(p["name"].strip().lower())
                                                  or p["name"].strip().lower().startswith(name))]
    if not hits:
        return None
    best = max(len(p["name"]) for p in hits)
    hits = [p for p in hits if len(p["name"]) == best]
    return hits[0]["id"] if len(hits) == 1 else None


def project_info(project_id: int):
    """What Rowan holds on a project besides its tasks, or None if there's no such project."""
    if project_id == 0:
        return {"id": 0, "name": "No project", "goal": "", "end_date": None, "notes": [], "meetings": [],
                "files": [], "contracts": [], "invoices": []}
    conn = get_connection()
    cur = conn.cursor()
    try:
        projects = _select(cur, ["projects"], "SELECT id, name, goal, end_date FROM projects")
        info = next((p for p in projects if p["id"] == project_id), None)
        if not info:
            return None
        info["notes"] = _select(cur, ["project_notes"], """
            SELECT note, created_at FROM project_notes WHERE project_id = %s
             ORDER BY created_at DESC, id DESC LIMIT 3""", (project_id,))
        info["meetings"] = _select(cur, ["meetings"], """
            SELECT id, title, status, started_at FROM meetings WHERE project_id = %s
             ORDER BY started_at DESC, id DESC LIMIT 5""", (project_id,))
        info["contracts"] = _select(cur, ["contract_reviews"], """
            SELECT id, mode, filename, status, created_at FROM contract_reviews
             WHERE LOWER(TRIM(project)) = LOWER(TRIM(%s)) ORDER BY id DESC LIMIT 5""", (info["name"],))
        invoices = _select(cur, ["invoice_emails"], """
            SELECT invoice_number, period, project_name, client_name, amount, status, sent_at
              FROM invoice_emails ORDER BY period DESC, invoice_number DESC""")
        info["invoices"] = [i for i in invoices if _invoice_owner(i["project_name"] or i["client_name"],
                                                                  projects) == project_id][:4]
    finally:
        cur.close()
        conn.close()
    info["files"] = reg.project_files(project_id)
    return info


# ============================================================
# HELPERS
# ============================================================

def list_url(**kw) -> str:
    q = urlencode({k: v for k, v in kw.items() if v})
    return "/projects" + (f"?{q}" if q else "")


def project_url(project_id: int, **kw) -> str:
    q = urlencode({k: v for k, v in kw.items() if v})
    return f"/projects/{project_id}" + (f"?{q}" if q else "")


def _day(d) -> str:
    if not d:
        return ""
    if hasattr(d, "hour"):
        d = (d.astimezone(reg.ET) if d.tzinfo else d).date()
    return d.strftime("%b %-d") if d.year == reg.today().year else d.strftime("%b %-d, %Y")


def _late_class(n: int) -> str:
    return " class='late'" if n else ""


# ============================================================
# PROJECTS LIST
# ============================================================

def _top(view: str) -> str:
    def tab(label, href, on):
        return f"<a href='{href}'{' class=on aria-current=page' if on else ''}>{label}</a>"
    return f"""
    <div class='pj-top'><h1>Projects</h1>
        <div class='pj-seg'>{tab("By project", "/projects", view != "all")}{tab("All tasks", list_url(view="all"), view == "all")}</div>
    </div>"""


def _project_row(p: dict) -> str:
    goal = f"<span class='pj-sub'>{esc(p['goal'])}</span>" if p.get("goal") else ""
    return f"""
        <a class='pj-row' href='{project_url(p["id"])}'>
            <span class='pj-nm'><b>{esc(p["name"] or "")}</b>{goal}</span>
            <span class='pj-n'>{p["open"]}<i> open</i></span>
            <span class='pj-n'><span{_late_class(p["late"])}>{p["late"]}</span><i> overdue</i></span>
            <span class='pj-n'>{p["waiting"]}<i> waiting</i></span>
            <span class='pj-nx'>{esc(p["next"] or "Nothing open")}</span>
            <span class='pj-ac'>{_day(p["last"])}</span>
            <span class='pj-ch'><span class='ti ti-chevron-right'></span></span>
        </a>"""


def render_list(projects: list) -> str:
    total = {k: sum(p[k] for p in projects) for k in ("open", "late", "waiting")}
    all_url = list_url(view="all")
    kpis = f"""
    <div class='pj-kpis'>
        <a href='{all_url}'><b>{total["open"]}</b>Open tasks</a>
        <a href='{all_url}'><b{_late_class(total["late"])}>{total["late"]}</b>Overdue</a>
        <a href='{list_url(view="all", ball="waiting")}'><b>{total["waiting"]}</b>Waiting on others</a>
    </div>"""
    idle = [p for p in projects if (p["status"] or "").lower() in INACTIVE]
    active = [p for p in projects if p not in idle]
    own = [p for p in active if p["id"] == 0 or (p["name"] or "").strip().lower() in OWN_PROJECTS]
    sections = ""
    for title, rows in (("Client projects", [p for p in active if p not in own]),
                        ("Company and personal", own), ("Finished or on hold", idle)):
        if rows:
            sections += f"""
    <h2 class='pj-h'>{title}</h2>
    <div class='pj-box'>
        <div class='pj-row pj-head'><span>Project</span><span>Open</span><span>Overdue</span><span>Waiting</span><span>Top of the list</span><span>Last activity</span><span></span></div>
        {"".join(_project_row(p) for p in rows)}
    </div>"""
    return _top("list") + kpis + (sections or "<div class='empty'>No projects yet.</div>")


# ============================================================
# TASK LIST (one project, or all of them)
# ============================================================

def _task_row(t: dict, latest: dict, back: str, show_project: bool) -> str:
    done = t["status"] != "open"
    url = f"/task/{t['id']}?back={quote(back, safe='')}"
    meta = []
    if show_project:
        meta.append(esc(t.get("project") or "No project"))
    if done:
        meta.append(f"closed {_day(t['completed_at'])}" if t.get("completed_at") else "closed")
    elif t["due_date"]:
        n = (reg.today() - t["due_date"]).days
        meta.append(f"<span class='late'>{n} day{'s' if n != 1 else ''} late</span>" if n > 0
                    else "due today" if n == 0 else f"due {_day(t['due_date'])}")
    if t["ball_in_court"] == "waiting":
        meta.append("waiting on " + esc(t["waiting_on"] or "others"))
    if t["blocking"] and not done:
        meta.append("blocking")
    if t.get("source_url"):
        meeting = t["source_url"].startswith("/meetings/")
        meta.append(f"<a class='pj-src' href='{esc(t['source_url'])}'"
                    + (">from a meeting</a>" if meeting else " target='_blank' rel='noopener'>from an email</a>"))
    u = latest.get(t["id"]) or {}
    note = u.get("body") or u.get("action_detail") or ""
    note = f"<div class='pj-up'>Latest update: {esc(note)}</div>" if note else ""
    if done:
        check = (f"<form method='post' action='/reopen/{t['id']}'><button class='pj-ck on' title='Reopen' "
                 f"aria-label='Reopen task'><i class='ti ti-check'></i></button></form>")
        act = f"<a class='pj-q' href='{esc(url)}'>Log</a>"
    else:
        check = (f"<form method='post' action='/complete/{t['id']}'><button class='pj-ck' title='Mark done' "
                 f"aria-label='Mark done'><i class='ti ti-check'></i></button></form>")
        act = (f"<a class='pj-q' href='{esc(url)}'>Update</a>"
               f"<form method='post' action='/snooze/{t['id']}'><button class='pj-q'>+3 days</button></form>")
    return f"""
        <div class='pj-t{" done" if done else ""}'>{check}
            <div class='pj-tb'><a class='pj-tx' href='{esc(url)}'>{esc(t["description"] or "")}</a>
                <div class='pj-m'>{", ".join(meta)}</div>{note}</div>
            <div class='pj-a'>{act}</div>
        </div>"""


def _add_form(back: str, project: int, projects: list, groups: list, group: int) -> str:
    if projects is None:
        where = f"<input type='hidden' name='project_id' value='{project}'>"
    else:
        where = ("<div><label>Project</label><select name='project_id'><option value='0'>No project</option>"
                 + "".join(f"<option value='{p['id']}'>{esc(p['name'] or '')}</option>" for p in projects)
                 + "</select></div>")
    if groups:
        where += ("<div><label>Group</label><select name='milestone_id'><option value='0'>No group</option>"
                  + "".join(f"<option value='{g['id']}'{' selected' if g['id'] == group else ''}>{esc(g['name'])}</option>"
                            for g in groups) + "</select></div>")
    return f"""
    <details class='pj-add'><summary><i class='ti ti-plus'></i> Add a task</summary>
        <form method='post' action='/tasks/add' class='add-form'>
            <input type='hidden' name='back' value='{esc(back)}'>
            <div class='f-wide'><label>Task</label><input type='text' name='description' required autocomplete='off'
                 placeholder='e.g. Send GC the revised bid schedule'></div>
            {where}
            <div><label>Due (blank = {reg.DEFAULT_DUE_DAYS} days)</label><input type='date' name='due_date'></div>
            <div><label>Priority</label><select name='priority'><option value='high'>High</option>
                <option value='medium' selected>Medium</option><option value='low'>Low</option></select></div>
            <div><label>Waiting on (optional)</label><input type='text' name='waiting_on' placeholder='Blank = yours'></div>
            <div class='f-check'><label><input type='checkbox' name='blocking' value='1'> Blocking</label></div>
            <button type='submit'>Add task</button>
        </form>
    </details>"""


def render_tasks(tasks: list, latest: dict, url, show: str, ball: str, every: bool, added: int,
                 project: int = None, projects: list = None, groups: list = (), group: int = 0) -> str:
    """The filterable task list. url(**kw) builds this page's address with the given filters."""
    here = {"show": show, "ball": ball, "group": group, "all": 1 if every else 0}
    back = url(**here)

    def chip(label, on, **kw):
        q = {**here, "all": 0, **kw}
        return f"<a class='filter-btn{' active' if on else ''}' href='{esc(url(**q))}'>{label}</a>"

    is_open = show != "completed"
    chips = (chip("Everyone", is_open and not ball, show="", ball="")
             + chip("Mine", is_open and ball == "me", show="", ball="me")
             + chip("Waiting on others", is_open and ball == "waiting", show="", ball="waiting")
             + chip("Completed", not is_open, show="completed", ball=""))
    filters = f"<div class='filters'>{chips}</div>"
    if groups:
        filters += ("<div class='filters'>" + chip("All groups", not group, group=0)
                    + "".join(chip(f"{esc(g['name'])} ({g['open']})", group == g["id"], group=g["id"])
                              for g in groups) + "</div>")

    show_project = project is None
    rows = ""
    if groups and not group:
        names = [(g["id"], g["name"]) for g in groups]
        known = {g for g, _ in names}
        for gid, name in names + [(None, "No group")]:
            part = [t for t in tasks if t["milestone_id"] == gid
                    or (gid is None and t["milestone_id"] not in known)]
            if part:
                rows += (f"<div class='pj-g'>{esc(name)} ({len(part)})</div>"
                         + "".join(_task_row(t, latest, back, show_project) for t in part))
    else:
        shown = tasks if every else tasks[:PAGE_SIZE]
        rows = "".join(_task_row(t, latest, back, show_project) for t in shown)
        if len(tasks) > len(shown):
            rows += f"<a class='pj-more' href='{esc(url(**{**here, 'all': 1}))}'>Show all {len(tasks)}</a>"
    if not rows:
        rows = f"<div class='pj-none'>{'Nothing open here.' if is_open else 'Nothing completed yet.'}</div>"
    note = f"<div class='pj-ok'><i class='ti ti-check'></i> Task #{added} added</div>" if added else ""
    title = "Open tasks, most urgent first" if is_open else "Recently completed"
    return f"""{note}{_add_form(back, project or 0, projects, groups, group)}{filters}
    <div class='pj-box'><h2 class='pj-bh'>{title}</h2>{rows}</div>"""


def render_all(task_html: str) -> str:
    return _top("all") + task_html


# ============================================================
# ONE PROJECT
# ============================================================

MEETING_STATUS = {"live": "notes still open", "processing": "being written up", "review": "ready to review",
                  "closed": "closed"}
CONTRACT_STATUS = {"running": "in progress", "done": "finished", "error": "failed"}


def _item(title: str, sub: str, href: str = "", external: bool = False) -> str:
    inner = f"<span>{title}</span><small>{sub}</small>"
    if not href:
        return f"<div class='pj-i'>{inner}</div>"
    tgt = " target='_blank' rel='noopener'" if external else ""
    return f"<a class='pj-i' href='{esc(href)}'{tgt}>{inner}</a>"


def _note(n: dict) -> str:
    text = (n["note"] or "").strip()
    if len(text) <= 200:
        return _item(f"<span class='pj-pre'>{esc(text)}</span>", _day(n["created_at"]))
    return (f"<details class='pj-i pj-nt'><summary><span>{esc(text[:160].rsplit(' ', 1)[0])}…</span>"
            f"<small>{_day(n['created_at'])}, show all</small></summary><span class='pj-pre'>{esc(text)}</span></details>")


def _panels(info: dict) -> str:
    def file_item(f):
        return _item(esc(f["file_name"] or "Untitled"),
                     f"{'Photo' if f['kind'] == 'photo' else 'File'}, {_day(f['created_at'])}", f["web_url"], True)

    def invoice(i):
        sent = f"Emailed {_day(i['sent_at'])}".strip() if i["status"] == "sent" else (
            "Not emailed from Rowan yet" if i["status"] == "pending" else (i["status"] or "").capitalize())
        return _item(f"INV-{i['invoice_number']}, ${float(i['amount'] or 0):,.0f}", f"{esc(i['period'])}, {esc(sent)}")

    files = [file_item(f) for f in info["files"]]
    if len(files) > 5:
        files = files[:5] + [f"<details class='pj-i'><summary>Show {len(files) - 5} more</summary>"
                             + "".join(files[5:]) + "</details>"]
    parts = (
        ("Notes", [_note(n) for n in info["notes"]]),
        ("Meetings", [_item(esc(m["title"]), f"{_day(m['started_at'])}, {MEETING_STATUS.get(m['status'], esc(m['status']))}",
                            f"/meetings/{m['id']}") for m in info["meetings"]]),
        ("Files", files),
        ("Contract reviews", [_item(esc(c["filename"] or c["mode"].capitalize()),
                                    f"{c['mode'].capitalize()}, {CONTRACT_STATUS.get(c['status'], esc(c['status']))}, "
                                    f"{_day(c['created_at'])}", f"/contracts/{c['id']}") for c in info["contracts"]]),
        ("Invoices", [invoice(i) for i in info["invoices"]]),
    )
    out = "".join(f"<section class='pj-box pj-p'><h2>{t}</h2>{''.join(items)}</section>" for t, items in parts if items)
    missing = [t.lower() for t, items in parts if not items]
    if missing:
        out += f"<p class='pj-miss'>Nothing saved yet for: {', '.join(missing)}.</p>"
    return out


def render_project(info: dict, c: dict, task_html: str, schedule_html: str = "") -> str:
    bits = []
    if info.get("goal"):
        bits.append(f"Goal: {esc(info['goal'])}")
    if info.get("end_date"):
        bits.append(f"End date: {info['end_date'].strftime('%b %-d, %Y')}")
    goal = f"<p class='pj-goal'>{' · '.join(bits)}</p>" if bits else ""
    field = f"<a class='pj-btn' href='/field/{info['id']}'>Field view</a>" if info["id"] else ""
    side = f"<aside>{_panels(info)}</aside>" if info["id"] else ""
    return f"""
    <a class='pj-back' href='/projects'><i class='ti ti-arrow-left'></i> Projects</a>
    <div class='pj-top'><div><h1>{esc(info["name"] or "")}</h1>
        <p class='pj-sum'>{c["open"]} open, <span{_late_class(c["late"])}>{c["late"]} overdue</span>, {c["waiting"]} waiting on others</p>{goal}</div>
        {field}
    </div>
    {schedule_html}
    <div class='pj-cols'><div class='pj-main'>{task_html}</div>{side}</div>"""


CSS = f"""
        .pj {{ max-width: 1240px; margin: 0 auto; }}
        .pj .late {{ color: {PINK}; }}
        .pj form {{ margin: 0; }}
        .pj-top {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 14px; margin-bottom: 20px; }}
        .pj-top h1 {{ margin: 0; font-size: 26px; font-weight: 600; line-height: 1.2; color: #FFFFFF; }}
        .pj-seg {{ display: flex; gap: 4px; padding: 4px; background: #221D58; border: 1px solid #352F78; border-radius: 12px; }}
        .pj-seg a {{ display: flex; align-items: center; min-height: 38px; padding: 0 16px; border-radius: 8px; font-size: 13px;
                     color: #CBC7F0; text-decoration: none; }}
        .pj-seg a.on {{ background: #A83CC4; color: #FFFFFF; }}
        .pj-kpis {{ display: flex; flex-wrap: wrap; gap: 8px 32px; margin-bottom: 22px; }}
        .pj-kpis a {{ font-size: 13px; color: #ABA6DD; text-decoration: none; }}
        .pj-kpis b {{ display: block; font-size: 28px; font-weight: 600; line-height: 1.15; color: #FFFFFF; }}
        .pj-h {{ margin: 0 0 10px; font-size: 14px; font-weight: 600; color: #CBC7F0; }}
        .pj-box {{ background: #221D58; border: 1px solid #352F78; border-radius: 16px; overflow: hidden; margin-bottom: 26px; }}
        .pj-row {{ display: grid; align-items: center; gap: 4px 16px; padding: 16px 20px; border-top: 1px solid #352F78;
                   color: #E6E3FF; text-decoration: none;
                   grid-template-columns: minmax(0,2fr) 56px 72px 72px minmax(0,2.4fr) 96px 20px; }}
        a.pj-row:hover {{ background: #2A2468; }}
        .pj-head {{ border-top: none; padding: 11px 20px; font-size: 12px; color: #ABA6DD; }}
        .pj-nm b {{ display: block; font-size: 15px; font-weight: 600; color: #FFFFFF; }}
        .pj-sub {{ display: block; font-size: 12px; color: #ABA6DD; }}
        .pj-n {{ font-size: 15px; font-weight: 500; }}
        .pj-n i {{ display: none; font-style: normal; font-size: 13px; font-weight: 400; color: #ABA6DD; }}
        .pj-nx {{ font-size: 13px; line-height: 1.4; color: #CBC7F0; min-width: 0; overflow-wrap: anywhere; }}
        .pj-ac {{ font-size: 13px; color: #ABA6DD; }}
        .pj-ch {{ color: #9993D0; }}

        .pj-back {{ display: inline-flex; align-items: center; gap: 6px; min-height: 36px; margin: -8px 0 6px; font-size: 13px;
                    color: #CBC7F0; text-decoration: none; }}
        .pj-sum, .pj-goal {{ margin: 6px 0 0; font-size: 14px; color: #CBC7F0; }}
        .pj-goal {{ margin-top: 2px; color: #ABA6DD; }}
        .pj-btn {{ display: flex; align-items: center; min-height: 44px; padding: 0 16px; border: 1px solid #4A4396;
                   border-radius: 10px; font-size: 14px; text-decoration: none; }}
        .pj-cols {{ display: flex; gap: 20px; align-items: flex-start; }}
        .pj-main {{ flex: 1 1 0; min-width: 0; }}
        .pj-cols aside {{ width: 330px; flex-shrink: 0; }}

        .pj-add {{ margin-bottom: 14px; }}
        .pj-add summary {{ list-style: none; cursor: pointer; display: inline-flex; align-items: center; gap: 6px; min-height: 44px;
                           padding: 0 16px; border-radius: 10px; background: #A83CC4; color: #FFFFFF; font-size: 14px; font-weight: 500; }}
        .pj-add summary::-webkit-details-marker {{ display: none; }}
        .pj-add .add-form {{ margin: 12px 0 0; }}
        .pj-add .f-wide {{ flex: 1 1 320px; }}
        .pj-add .f-wide input {{ width: 100%; }}
        .pj-add label {{ text-transform: none; letter-spacing: 0; font-size: 12px; color: #ABA6DD; }}
        .pj-add .f-check label {{ display: flex; align-items: center; gap: 7px; font-size: 14px; color: #E6E3FF; padding: 9px 0; margin: 0; }}
        .pj-add .f-check input {{ width: auto !important; }}
        .pj-ok {{ background: rgba(43,212,160,0.12); color: #2bd4a0; border-radius: 10px; padding: 10px 14px; margin-bottom: 14px; font-size: 14px; }}

        .pj-bh {{ margin: 0; padding: 13px 18px; font-size: 14px; font-weight: 600; color: #FFFFFF; }}
        .pj-g {{ padding: 10px 18px; border-top: 1px solid #352F78; background: #2A2563; font-size: 13px; font-weight: 600; }}
        .pj-t {{ display: flex; align-items: flex-start; gap: 14px; padding: 12px 16px 12px 12px; border-top: 1px solid #352F78; }}
        .pj-ck {{ width: 34px; height: 34px; display: flex; align-items: center; justify-content: center; padding: 0; cursor: pointer;
                  border-radius: 50%; border: 1.5px solid #7A73C4; background: none; color: transparent; font-size: 17px; }}
        .pj-ck:hover {{ color: #CBC7F0; }}
        .pj-ck.on {{ background: #2bd4a0; border-color: #2bd4a0; color: #14113A; }}
        .pj-tb {{ flex: 1 1 0; min-width: 0; font-size: 14px; line-height: 1.45; overflow-wrap: anywhere; }}
        .pj-tx {{ color: #F3F1FF; text-decoration: none; }}
        .pj-tx:hover {{ text-decoration: underline; }}
        .pj-t.done .pj-tx {{ color: #ABA6DD; text-decoration: line-through; }}
        .pj-m, .pj-up {{ font-size: 12.5px; color: #ABA6DD; }}
        .pj-src {{ text-underline-offset: 2px; }}
        .pj-up {{ color: #CBC7F0; margin-top: 3px; }}
        .pj-a {{ display: flex; gap: 2px; flex-shrink: 0; }}
        .pj-q {{ display: flex; align-items: center; min-height: 36px; padding: 0 10px; border: none; border-radius: 8px; background: none;
                 font-family: inherit; font-size: 13px; color: #CBC7F0; text-decoration: none; cursor: pointer; }}
        .pj-q:hover {{ background: #352F78; }}
        .pj-more {{ display: block; padding: 14px; border-top: 1px solid #352F78; text-align: center; font-size: 13px; color: {PINK};
                    text-decoration: none; }}
        .pj-none {{ padding: 22px 18px; border-top: 1px solid #352F78; font-size: 14px; color: #ABA6DD; }}

        .pj-p {{ padding: 14px 18px; margin-bottom: 14px; }}
        .pj-p h2 {{ margin: 0 0 4px; font-size: 14px; font-weight: 600; color: #FFFFFF; }}
        .pj-i {{ display: block; padding: 7px 0; font-size: 13px; line-height: 1.45; color: #E6E3FF; text-decoration: none; overflow-wrap: anywhere; }}
        a.pj-i:hover span {{ text-decoration: underline; }}
        .pj-i small {{ display: block; font-size: 12px; color: #ABA6DD; }}
        .pj-i summary {{ cursor: pointer; list-style: none; }}
        .pj-i summary::-webkit-details-marker {{ display: none; }}
        .pj-nt[open] summary span {{ display: none; }}
        .pj-pre {{ white-space: pre-line; }}
        .pj-miss {{ margin: 0 4px; font-size: 13px; color: #ABA6DD; }}

        @media (max-width: 760px) {{
            .pj-head, .pj-ch {{ display: none; }}
            .pj-row {{ display: flex; flex-wrap: wrap; padding: 14px 16px; }}
            .pj-head + .pj-row {{ border-top: none; }}
            .pj-row.pj-head {{ display: none; }}
            .pj-nm, .pj-nx {{ flex: 1 0 100%; }}
            .pj-nx {{ order: 2; }}
            .pj-n i {{ display: inline; }}
            .pj-ac {{ margin-left: auto; }}
            .pj-cols {{ flex-direction: column; align-items: stretch; }}
            .pj-main {{ flex: none; }}
            .pj-cols aside {{ width: 100%; }}
            .pj-t {{ flex-wrap: wrap; row-gap: 0; padding-bottom: 4px; }}
            .pj-a {{ width: 100%; padding-left: 38px; }}
            .pj-q {{ min-height: 44px; }}
        }}
"""
