"""
tracker_page.py — HTML for /trackers and /trackers/{id}. Logic in tracker.py,
routes in dashboard.py. Layout follows Lorraine's SOUNDBATH weekly tracker:
summary tiles, then Lease Items / RFP Items / Workstream, cards per firm with
we-owe / they-owe checklists.
"""
import html
from urllib.parse import urlencode

from tracker import CARD_STATUSES, SECTIONS, PRIORITY_RANK

esc = lambda v: html.escape(str(v or ""))

STATUS_COLOR = {"Not started": "#847FC0", "In progress": "#4FD1E8", "Blocked": "#FF5C8A", "Done": "#2bd4a0"}
PRIORITY_COLOR = {"High": "#FF5C8A", "Medium": "#f5a623", "Low": "#ABA6DD"}
KIND_LABEL = {"handoff": "Handoff", "combined": "Combined", "tracker": "Tracker"}

CSS = """
    .tk-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 12px; flex-wrap: wrap; margin-bottom: 6px; }
    .tk-eyebrow { font-size: 11px; letter-spacing: 1.5px; text-transform: uppercase; color: #4FD1E8; }
    .tk-title { font-size: 24px; font-weight: 600; color: #FFFFFF; margin: 2px 0 4px; }
    .tk-sub { font-size: 12.5px; color: #9993D0; max-width: 760px; line-height: 1.5; }
    .tk-sub a { color: #E0B0FF; }
    .tk-switch { display: flex; gap: 6px; flex-wrap: wrap; margin: 10px 0 14px; }
    .tk-switch a { font-size: 13px; text-decoration: none; color: #CBC7F0; border: 1px solid #352F78; border-radius: 999px; padding: 6px 12px; }
    .tk-switch a.on { color: #FFFFFF; border-color: #FF4F8B; box-shadow: 0 0 0 1px #FF4F8B; }
    .tk-tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin: 8px 0 16px; }
    .tk-tile { background: rgba(34,29,88,0.72); border: 1px solid #352F78; border-radius: 14px; padding: 12px 14px; text-decoration: none; color: inherit; }
    .tk-tile:hover { border-color: #B45CF0; }
    .tk-tile b { display: block; font-size: 26px; font-weight: 600; color: #FFFFFF; line-height: 1.1; }
    .tk-tile.hot b { color: #FF8FC4; }
    .tk-tile span { font-size: 12px; color: #9993D0; }
    .tk-filters { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 18px; }
    .tk-filters select, .tk-filters input { font-family: inherit; background: #14113A; border: 1px solid #352F78; border-radius: 8px;
        color: #F3F1FF; padding: 8px 10px; font-size: 13.5px; color-scheme: dark; }
    .tk-filters input { min-width: 220px; }
    .tk-filters button, .tk-add button { font-family: inherit; border: none; border-radius: 8px; padding: 8px 13px; cursor: pointer;
        color: #FFFFFF; font-weight: 500; background: linear-gradient(90deg, #FF4F8B, #9B4DEB); }
    .tk-filters a { font-size: 13px; color: #ABA6DD; }
    .tk-sec { margin: 26px 0 10px; padding-bottom: 6px; border-bottom: 2px solid #F3F1FF22; display: flex; gap: 10px; align-items: baseline; }
    .tk-sec h2 { font-size: 19px; color: #FFFFFF; margin: 0; }
    .tk-sec span { font-size: 12px; color: #847FC0; }
    .tk-sec-d { font-size: 12.5px; color: #9993D0; margin: -4px 0 10px; }
    .tk-disc { font-size: 11px; letter-spacing: 1.5px; text-transform: uppercase; color: #4FD1E8; margin: 18px 0 8px; }
    .tk-card { background: rgba(34,29,88,0.72); border: 1px solid #352F78; border-left: 4px solid #4FD1E8; border-radius: 14px;
        padding: 14px 16px; margin-bottom: 12px; scroll-margin-top: 80px; }
    .tk-card-h { display: flex; justify-content: space-between; gap: 10px; align-items: flex-start; }
    .tk-card-t { font-size: 15.5px; font-weight: 600; color: #FFFFFF; }
    .tk-meta { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12px; color: #ABA6DD; margin: 6px 0 4px; align-items: center; }
    .tk-meta .pr { font-weight: 600; }
    .tk-meta .owe { color: #f5a623; }
    .tk-meta .late { color: #FF8FC4; font-weight: 600; }
    .tk-meta .fu { color: #FF5C8A; }
    .tk-meta .cnt { font-family: ui-monospace, Menlo, monospace; color: #CBC7F0; }
    .tk-status select { font-family: inherit; background: #14113A; border: 1px solid #352F78; border-radius: 8px; color: #F3F1FF;
        padding: 6px 8px; font-size: 12.5px; color-scheme: dark; }
    .tk-items { list-style: none; margin: 8px 0 0; padding: 8px 0 0; border-top: 1px dashed #352F78; }
    .tk-item { display: flex; gap: 10px; align-items: flex-start; padding: 6px 0; scroll-margin-top: 90px; }
    .tk-item form { margin: 0; flex-shrink: 0; }
    .tk-item button.cb { width: 20px; height: 20px; border-radius: 5px; border: 1.5px solid #6E68B0; background: transparent;
        cursor: pointer; color: #fff; font-size: 13px; line-height: 1; padding: 0; margin-top: 1px; }
    .tk-item.done button.cb { background: #2bd4a0; border-color: #2bd4a0; }
    .tk-item .tx { flex: 1; font-size: 14px; color: #E6E3FF; line-height: 1.45; min-width: 0; }
    .tk-item.done .tx { color: #7C77B3; text-decoration: line-through; }
    .tk-item .tag { flex-shrink: 0; font-size: 11px; font-family: ui-monospace, Menlo, monospace; padding-top: 3px; white-space: nowrap; }
    .tk-item .tag.we { color: #4FD1E8; } .tk-item .tag.they { color: #f5a623; }
    .tk-chip { display: inline-block; font-size: 11px; border-radius: 6px; padding: 1px 6px; margin-left: 6px; vertical-align: 1px;
        background: #B45CF022; color: #E0B0FF; text-decoration: none; text-decoration-line: none; }
    .tk-chip.due { background: #4FD1E81c; color: #9FE6F2; }
    .tk-chip.late { background: #FF4F8B22; color: #FF8FC4; }
    .tk-foot { margin-top: 8px; font-size: 12.5px; color: #9993D0; line-height: 1.5; }
    .tk-foot .ct { color: #4FD1E8; font-family: ui-monospace, Menlo, monospace; font-size: 12px; margin-bottom: 4px; word-break: break-word; }
    .tk-foot details summary { cursor: pointer; color: #ABA6DD; }
    .tk-add { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; align-items: center; }
    .tk-add input[type=text] { flex: 1; min-width: 200px; }
    .tk-add input, .tk-add select { font-family: inherit; background: #14113A; border: 1px solid #352F78; border-radius: 8px;
        color: #F3F1FF; padding: 7px 9px; font-size: 13px; color-scheme: dark; }
    .tk-add label { font-size: 12.5px; color: #ABA6DD; display: inline-flex; gap: 5px; align-items: center; }
    .tk-list a.row { display: flex; justify-content: space-between; gap: 12px; text-decoration: none; color: inherit;
        background: rgba(34,29,88,0.72); border: 1px solid #352F78; border-radius: 14px; padding: 14px 16px; margin-bottom: 10px; }
    .tk-list a.row:hover { border-color: #B45CF0; }
    .tk-empty { color: #9993D0; padding: 20px 4px; }
    @media (max-width: 760px) {
        .tk-tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .tk-card-h { flex-direction: column; }
        .tk-filters input { min-width: 0; flex: 1; }
    }
"""


def _due_chip(d, today) -> str:
    if not d:
        return ""
    cls = "late" if d < today else "due"
    return f"<span class='tk-chip {cls}'>{'Overdue · ' if d < today else 'Due '}{d.strftime('%b %-d')}</span>"


def list_page(rows: list, project_name, project_id: int = 0) -> str:
    title = f"{esc(project_name)} trackers" if project_name else "Trackers"
    if not rows:
        return f"<div class='tk-title'>{title}</div><div class='tk-empty'>No trackers yet.</div>"
    out = []
    for r in rows:
        out.append(f"""
        <a class='row' href='/trackers/{r['id']}'>
            <div><div class='tk-card-t'>{esc(r['name'])}</div>
                 <div class='tk-meta'><span>{esc(r['project'])}</span><span>{KIND_LABEL.get(r['kind'], r['kind'])}</span>
                 {f"<span>as of {r['as_of'].strftime('%b %-d, %Y')}</span>" if r['as_of'] else ''}</div></div>
            <div class='tk-meta' style='text-align:right'><span class='cnt'>{r['cards']} cards · {r['open_items']}/{r['items']} open</span></div>
        </a>""")
    back = f"<a href='/tasks?project={project_id}' style='color:#E0B0FF;font-size:13px'>← {esc(project_name)} tasks</a>" if project_id else ""
    return f"{back}<div class='tk-title'>{title}</div><div class='tk-list'>{''.join(out)}</div>"


def _link(tid, **params) -> str:
    q = {k: v for k, v in params.items() if v}
    return f"/trackers/{tid}" + (("?" + urlencode(q)) if q else "")


def _item_html(tid: int, i: dict, today) -> str:
    done = i["done"]
    chips = ""
    for task_id in i["task_ids"] or []:
        chips += f"<a class='tk-chip' href='/task/{task_id}' title='Rowan task'>task #{task_id}</a>"
    if not done:
        chips += _due_chip(i["due"], today)
    if i["origin"] == "rowan_task":
        chips += "<span class='tk-chip' style='background:#2bd4a01a;color:#7FE8C4'>from Rowan tasks</span>"
    return f"""
        <li class='tk-item{' done' if done else ''}' id='item-{i['id']}'>
            <form method='post' action='/trackers/{tid}/items/{i['id']}/toggle'>
                <button class='cb' type='submit' aria-label='{'Untick' if done else 'Tick'}'>{'✓' if done else ''}</button>
            </form>
            <div class='tx'>{esc(i['text'])}{chips}</div>
            <div class='tag {i['owe']}'>{i['owe']} owe</div>
        </li>"""


def _card_html(tid: int, c: dict, items: list, today) -> str:
    all_items = c["items"]
    n_done = sum(1 for i in all_items if i["done"])
    they_owe = sum(1 for i in all_items if not i["done"] and i["owe"] == "they")
    color = STATUS_COLOR.get(c["status"], "#847FC0")
    overdue = c["status"] != "Done" and c["due_date"] and c["due_date"] < today
    due = ""
    if c["due_date"] and c["status"] != "Done":
        due = (f"<span class='late'>Overdue · due {c['due_date'].strftime('%b %-d')}</span>" if overdue
               else f"<span>Due {c['due_date'].strftime('%b %-d')}</span>")
    opts = "".join(f"<option{' selected' if s == c['status'] else ''}>{s}</option>" for s in CARD_STATUSES)
    items_html = "".join(_item_html(tid, i, today) for i in items)
    foot = ""
    if c["contacts"]:
        foot += f"<div class='ct'>{esc(c['contacts'])}</div>"
    if c["notes"]:
        foot += f"<details><summary>Notes</summary><div style='margin-top:4px'>{esc(c['notes'])}</div></details>"
    add = f"""
        <details style='margin-top:6px'><summary style='font-size:12.5px;color:#ABA6DD;cursor:pointer'>+ Add item</summary>
        <form class='tk-add' method='post' action='/trackers/{tid}/cards/{c['id']}/items/add'>
            <input type='text' name='text' placeholder='New item' required>
            <select name='owe'><option value='we'>we owe</option><option value='they'>they owe</option></select>
            <input type='date' name='due_date'>
            <label><input type='checkbox' name='make_task' value='1'> also a Rowan task</label>
            <button type='submit'>Add</button>
        </form></details>"""
    return f"""
    <div class='tk-card' id='card-{c['id']}' style='border-left-color:{color}'>
        <div class='tk-card-h'>
            <div class='tk-card-t'>{esc(c['title'])}</div>
            <form class='tk-status' method='post' action='/trackers/{tid}/cards/{c['id']}/status'>
                <select name='status' onchange='this.form.submit()' style='border-color:{color}'>{opts}</select>
            </form>
        </div>
        <div class='tk-meta'>
            <span class='pr' style='color:{PRIORITY_COLOR.get(c["priority"], "#ABA6DD")}'>{esc(c['priority'])}</span>
            {f"<span>{esc(c['people'])}</span>" if c['people'] else ''}
            {f"<span class='owe'>{they_owe} they owe</span>" if they_owe else ''}
            {"<span class='fu'>Follow-up due</span>" if c['follow_up'] and c['status'] != 'Done' else ''}
            {due}
            <span class='cnt'>{n_done}/{len(all_items)} items</span>
        </div>
        {f"<ul class='tk-items'>{items_html}</ul>" if items_html else ''}
        <div class='tk-foot'>{foot}{add}</div>
    </div>"""


def view_page(t: dict, s: dict, today, siblings: list, section: str = "", owe: str = "", show: str = "open",
              q: str = "") -> str:
    tid = t["id"]
    ql = (q or "").strip().lower()

    def item_visible(i):
        if show == "open" and i["done"]:
            return False
        if owe in ("we", "they") and i["owe"] != owe:
            return False
        return True

    def card_match(c):
        if not ql:
            return True
        hay = " ".join([c["title"], c["people"] or "", c["contacts"] or "", c["notes"] or "", c["discipline"] or ""]
                       + [i["text"] for i in c["items"]]).lower()
        return ql in hay

    sections_html = ""
    for sec in SECTIONS:
        if section and section != sec:
            continue
        cards = [c for c in t["cards"] if c["section"] == sec and card_match(c)]
        rendered, disc = [], None
        for c in cards:
            items = [i for i in c["items"] if item_visible(i)]
            filtering = show == "open" or owe in ("we", "they")
            if filtering and not items and not (show == "open" and not c["items"] and c["status"] != "Done"):
                continue  # nothing left to show on this card
            if c["discipline"] and c["discipline"] != disc:
                disc = c["discipline"]
                n = sum(1 for x in cards if x["discipline"] == disc)
                rendered.append(f"<div class='tk-disc'>{esc(disc)} · {n}</div>")
            rendered.append(_card_html(tid, c, items, today))
        if not rendered:
            continue
        n_cards = sum(1 for r in rendered if r.lstrip().startswith("<div class='tk-card'"))
        desc = {"Lease Items": "Everything needed to sign the lease, including entity, EIN and bank account",
                "RFP Items": "Everything needed to reach an RFP decision, by discipline",
                "Workstream": "Active design-team and project work"}.get(sec, "")
        sections_html += (f"<div class='tk-sec'><h2>{esc(sec)}</h2><span>{n_cards} shown</span></div>"
                          f"<div class='tk-sec-d'>{esc(desc)}</div>{''.join(rendered)}")
    if not sections_html:
        sections_html = "<div class='tk-empty'>Nothing matches these filters.</div>"

    sec_tiles = "".join(
        f"<a class='tk-tile' href='{_link(tid, section=sec, show=show)}'><b>{s['sections'][sec][0]}</b>"
        f"<span>{esc(sec)} · {s['sections'][sec][1]} open</span></a>" for sec in SECTIONS)
    tiles = f"""
    <div class='tk-tiles'>
        {sec_tiles}
        <div class='tk-tile{' hot' if s['overdue_cards'] else ''}'><b>{s['overdue_cards']}</b><span>Overdue cards (past due, not done)</span></div>
        <a class='tk-tile' href='{_link(tid, owe="they", show="open")}'><b>{s['they_owe']}</b><span>Open items they owe us</span></a>
        <a class='tk-tile' href='{_link(tid, owe="we", show="open")}'><b>{s['we_owe']}</b><span>Open items we owe</span></a>
        <div class='tk-tile{' hot' if s['follow_ups'] else ''}'><b>{s['follow_ups']}</b><span>Cards with follow-up due</span></div>
        <div class='tk-tile'><b>{s['open']}/{s['total']}</b><span>Items open · {s['linked']} linked to Rowan tasks</span></div>
    </div>"""

    sec_opts = "<option value=''>All sections</option>" + "".join(
        f"<option{' selected' if section == x else ''}>{x}</option>" for x in SECTIONS)
    owe_opts = "".join(f"<option value='{v}'{' selected' if owe == v else ''}>{l}</option>"
                       for v, l in (("", "We owe + they owe"), ("we", "We owe"), ("they", "They owe")))
    show_opts = "".join(f"<option value='{v}'{' selected' if show == v else ''}>{l}</option>"
                        for v, l in (("open", "Open items"), ("all", "Everything")))
    filters = f"""
    <form class='tk-filters' method='get' action='/trackers/{tid}'>
        <select name='section' onchange='this.form.submit()'>{sec_opts}</select>
        <select name='owe' onchange='this.form.submit()'>{owe_opts}</select>
        <select name='show' onchange='this.form.submit()'>{show_opts}</select>
        <input type='search' name='q' value='{esc(q)}' placeholder='Search tasks, firms, people'>
        <button type='submit'>Filter</button>
        {f"<a href='/trackers/{tid}'>Clear</a>" if (section or owe or q or show != 'open') else ''}
    </form>"""

    switch = ""
    if len(siblings) > 1:
        switch = "<div class='tk-switch'>" + "".join(
            f"<a href='/trackers/{x['id']}' class='{'on' if x['id'] == tid else ''}'>{esc(x['name'])}</a>"
            for x in siblings) + "</div>"
    src = ""
    if t.get("source"):
        src = (f" Source: <a href='{esc(t['source_url'])}' target='_blank'>{esc(t['source'])}</a>."
               if t.get("source_url") else f" Source: {esc(t['source'])}.")
    as_of = f"As of {t['as_of'].strftime('%b %-d, %Y')}." if t.get("as_of") else ""
    back = (f"<a href='/tasks?project={t['project_id']}' style='color:#E0B0FF;font-size:13px'>← {esc(t['project'])} tasks</a>"
            if t.get("project_id") else "")
    return f"""
    {back}
    <div class='tk-head'>
        <div>
            <div class='tk-eyebrow'>{esc(t.get('project') or '')} · project tracker</div>
            <div class='tk-title'>{esc(t['name'])}</div>
            <div class='tk-sub'>{as_of}{src} {esc(t.get('notes') or '')}</div>
        </div>
    </div>
    {switch}
    {tiles}
    {filters}
    {sections_html}"""
