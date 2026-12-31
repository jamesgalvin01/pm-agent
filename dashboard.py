import os
import html as _html
from urllib.parse import quote_plus
from typing import Optional
from fastapi import FastAPI, Request, Form, Depends, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
import uvicorn

from db import get_connection
from auth import (
    create_login,
    verify_login_code,
    session_needs_refresh,
    consume_magic_link_token,
    create_session_jwt,
    require_auth,
    can_sign_in,
    decode_session_jwt,
    SESSION_COOKIE_NAME,
    SESSION_DURATION,
    ALLOWED_EMAIL,
)
from mailer import send_magic_link_email
from email_replies import run_reply_draft_pass, ensure_schema as ensure_email_schema
from outlook_mail import send_reply
from chat import router as chat_router
from sms_webhook import router as sms_router
from telegram_bot import router as telegram_router
from app_shell import router as app_shell_router, APP_HEAD, MOBILE_CSS, tab_bar
from graph_push import router as graph_push_router, start_keeper as start_graph_keeper
from field import router as field_router
import command_center
import sphere
import coastline

PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")

app = FastAPI()

# Mount chat routes (/chat page + /api/chat/* JSON endpoints)
app.include_router(chat_router)
app.include_router(sms_router)
app.include_router(telegram_router)
app.include_router(app_shell_router)     # manifest + icons for the phone app
app.include_router(graph_push_router)    # /graph/notify: real-time new-email notifications
app.include_router(field_router)         # /field: project pages for field PMs


@app.on_event("startup")
def _start_realtime_email():
    """Keep the Microsoft inbox subscription alive (renews every ~2 days)."""
    try:
        start_graph_keeper()
    except Exception as e:
        print(f"[startup] real-time email keeper failed to start: {e}")


@app.middleware("http")
async def renew_session(request: Request, call_next):
    """Re-issue a day-old session cookie so the phone app stays signed in while it's used."""
    response = await call_next(request)
    cookie = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie and response.status_code < 400 and session_needs_refresh(cookie):
        who = decode_session_jwt(cookie)
        if who:
            _set_session_cookie(response, who)
    return response


def _set_session_cookie(response, email: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=create_session_jwt(email),
        max_age=int(SESSION_DURATION.total_seconds()),
        httponly=True,
        secure=True,
        samesite="lax",
    )


# ============================================================
# SHARED STYLES — modern dark theme
# ============================================================
# One stylesheet shared across dashboard, leads, and login pages.
# Self-hosted, so fixed hex values (no CSS-variable theming) and a
# Google Fonts link for the Poppins typeface + Tabler icon font.

FONT_LINKS = """
    <link rel='preconnect' href='https://fonts.googleapis.com'>
    <link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>
    <link href='https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap' rel='stylesheet'>
    <link rel='stylesheet' href='https://cdn.jsdelivr.net/npm/@tabler/icons-webfont@3.7.0/dist/tabler-icons.min.css'>"""

BASE_CSS = """
        * { box-sizing: border-box; }
        body {
            font-family: 'Poppins', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            margin: 0;
            background: #14113A;
            color: #E6E3FF;
            -webkit-font-smoothing: antialiased;
        }
        a { color: inherit; }

        .header {
            display: flex; justify-content: space-between; align-items: center;
            padding: 18px 32px;
            background: #1B1747;
            border-bottom: 1px solid #352F78;
        }
        .header .brand { display: flex; align-items: center; gap: 12px; }
        .header .logo {
            width: 34px; height: 34px; border-radius: 9px;
            background: linear-gradient(135deg, #B45CF0, #FF4F8B);
            display: flex; align-items: center; justify-content: center;
            color: white; font-size: 19px;
            box-shadow: 0 0 20px rgba(180,92,240,0.35);
        }
        .header h1 {
            margin: 0; font-size: 16px; font-weight: 600;
            color: #FFFFFF; letter-spacing: -0.2px;
        }
        .header .sub { font-size: 13px; color: #847FC0; font-weight: 400; }
        .header nav { display: flex; align-items: center; gap: 4px; }
        .header nav a {
            color: #9993D0; text-decoration: none; font-size: 13px;
            padding: 7px 14px; border-radius: 8px; transition: all 0.15s ease;
        }
        .header nav a:hover { color: #E6E3FF; background: #2C2670; }
        .header nav a.active { color: #FFFFFF; background: #2C2670; }
        .header .user { font-size: 13px; color: #847FC0; display: flex; align-items: center; gap: 12px; }
        .header .user form button {
            background: none; border: none; color: #9993D0;
            cursor: pointer; font-size: 13px; font-family: inherit;
            padding: 0; transition: color 0.15s ease;
        }
        .header .user form button:hover { color: #E6E3FF; }

        .container { padding: 28px 32px; max-width: 1440px; }

        .section-title {
            font-size: 11px; font-weight: 600; color: #847FC0;
            text-transform: uppercase; letter-spacing: 1.5px;
            margin: 32px 0 14px;
        }
        .section-title:first-child { margin-top: 0; }

        .cards {
            display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
            gap: 14px; margin-bottom: 8px;
        }
        .card {
            background: #221D58; border: 1px solid #352F78; border-radius: 14px;
            padding: 18px; position: relative; overflow: hidden;
        }
        .card .rag-bar { position: absolute; top: 0; left: 0; width: 3px; height: 100%; }
        .card h3 { margin: 0 0 12px; font-size: 14px; font-weight: 600; color: #F3F1FF; }
        .card .rag-pill {
            display: inline-block; font-size: 10px; font-weight: 600;
            letter-spacing: 0.5px; padding: 4px 11px; border-radius: 20px;
        }
        .card .meta { font-size: 12px; color: #847FC0; margin: 14px 0 0; }

        .stat-card {
            background: #221D58; border: 1px solid #352F78; border-radius: 14px;
            padding: 18px; display: flex; flex-direction: column; justify-content: center;
        }
        .stat-card .number { font-size: 30px; font-weight: 700; letter-spacing: -1px; color: #B45CF0; }
        .stat-card .number.green { color: #2bd4a0; }
        a.stat-link { text-decoration: none; color: inherit; cursor: pointer;
            transition: border-color 0.15s ease, background 0.15s ease, transform 0.15s ease; }
        a.stat-link:hover { border-color: #B45CF0; background: #2A2468; }
        a.stat-link:active { transform: scale(0.98); }
        .stat-link .stat-arrow { color: #B45CF0; font-size: 14px; margin-left: 2px; }
        .stat-card .label {
            font-size: 11px; color: #9993D0; margin-top: 6px;
            text-transform: uppercase; letter-spacing: 0.8px;
        }

        .filters { display: flex; gap: 8px; margin-bottom: 18px; flex-wrap: wrap; }
        .filter-btn {
            font-size: 13px; padding: 7px 18px; border-radius: 8px;
            border: 1px solid #352F78; background: transparent; color: #ABA6DD;
            cursor: pointer; text-decoration: none; transition: all 0.15s ease;
        }
        .filter-btn:hover { color: #E6E3FF; border-color: #4A4396; }
        .filter-btn.active { background: #B45CF0; color: white; border-color: #B45CF0; }

        table {
            width: 100%; border-collapse: collapse;
            background: #221D58; border: 1px solid #352F78;
            border-radius: 14px; overflow: hidden;
        }
        th {
            background: transparent; color: #847FC0; padding: 13px 20px;
            text-align: left; font-size: 10px; font-weight: 600;
            text-transform: uppercase; letter-spacing: 1px;
            border-bottom: 1px solid #352F78;
        }
        td { padding: 16px 20px; border-bottom: 1px solid #2A2468; font-size: 13px; color: #E6E3FF; }
        tr:last-child td { border-bottom: none; }
        tr.complete td { color: #847FC0; }
        td s { color: #847FC0; }

        .pill {
            display: inline-flex; align-items: center; gap: 5px;
            font-size: 12px; font-weight: 500; padding: 6px 12px; border-radius: 8px;
        }
        .btn {
            font-family: inherit; font-size: 12px; font-weight: 500;
            border: none; padding: 6px 13px; border-radius: 8px; cursor: pointer;
            display: inline-flex; align-items: center; gap: 5px; transition: opacity 0.15s ease;
        }
        .btn:hover { opacity: 0.85; }
        .btn-done { background: rgba(43,212,160,0.12); color: #2bd4a0; }
        .btn-reopen { background: rgba(171,166,221,0.12); color: #ABA6DD; }
        .btn-delete { background: rgba(255,92,138,0.12); color: #FF5C8A; }

        .prio { font-weight: 600; }

        .add-form {
            background: #221D58; border: 1px solid #352F78; border-radius: 14px;
            padding: 20px; margin-bottom: 20px;
            display: flex; gap: 12px; flex-wrap: wrap; align-items: flex-end;
        }
        .add-form label { display: block; font-size: 11px; color: #847FC0; margin-bottom: 5px; text-transform: uppercase; letter-spacing: 0.5px; }
        .add-form input, .add-form select {
            font-family: inherit; padding: 9px 12px; background: #14113A;
            border: 1px solid #352F78; border-radius: 8px; font-size: 14px; color: #E6E3FF;
        }
        .add-form input:focus, .add-form select:focus { outline: none; border-color: #B45CF0; }
        .add-form button {
            font-family: inherit; background: #B45CF0; color: white; border: none;
            padding: 10px 20px; border-radius: 8px; cursor: pointer; font-size: 14px; font-weight: 500;
            transition: opacity 0.15s ease;
        }
        .add-form button:hover { opacity: 0.9; }
        .empty { color: #847FC0; text-align: center; padding: 28px; }"""


def page_head(title: str) -> str:
    return f"""
    <head>
        <title>{title}</title>
        {APP_HEAD}
        {FONT_LINKS}
        <style>{BASE_CSS}{MOBILE_CSS}</style>
    </head>"""


def header_html(email: str, active: str) -> str:
    def cls(name):
        return "active" if name == active else ""
    return f"""
        <div class='header'>
            <div class='brand'>
                <div class='logo brand-logo'><img src='/static/apple-touch-icon.png?v=2' alt='Rowan'></div>
                <h1>Rowan</h1>
                <span class='sub'>Miami Coastline</span>
            </div>
            <nav>
                <a href='/' class='{cls("sphere")}'>Home</a>
                <a href='/tasks' class='{cls("dashboard")}'>Tasks</a>
                <a href='/leads' class='{cls("leads")}'>Leads</a>
                <a href='/emails' class='{cls("emails")}'>Email</a>
                <a href='/meetings' class='{cls("meetings")}'>Meetings</a>
                <a href='/contracts' class='{cls("contracts")}'>Contracts</a>
                <a href='/chat' class='{cls("chat")}'>Chat</a>
                <a href='/field' class='{cls("field")}'>Field</a>
            </nav>
            <div class='user'>
                <span>{email}</span>
                <form method='post' action='/logout' style='display:inline'>
                    <button type='submit' aria-label='Sign out'><span class='signout-text'>Sign out</span><i class='ti ti-logout signout-icon'></i></button>
                </form>
            </div>
        </div>
        {tab_bar(active)}"""


# ============================================================
# AUTH ROUTES
# ============================================================

@app.get("/login", response_class=HTMLResponse)
def login_get(sent: int = 0, err: int = 0):
    if sent:
        notice = ""
        if err:
            notice = """
        <div class='note bad'>That code didn't work. Check the newest email, or send a new code.</div>"""
        body = f"""
            <h1>Check your email</h1>
            <p>Type the 6-digit code from the email. On a computer you can click the link in it instead.</p>
            {notice}
            <form method='post' action='/login/code'>
                <label>Sign-in code</label>
                <input class='code' type='text' name='code' inputmode='numeric' pattern='[0-9 ]*'
                       autocomplete='one-time-code' maxlength='7' required autofocus placeholder='000000'>
                <button type='submit'>Sign in</button>
            </form>
            <form method='get' action='/login'><button type='submit' class='ghost'>Send a new code</button></form>"""
    else:
        body = """
            <h1>Rowan</h1>
            <p>We'll email you a 6-digit code and a one-time link.</p>
            <form method='post' action='/login'>
                <label>Email address</label>
                <input type='email' name='email' required autofocus autocomplete='email'>
                <button type='submit'>Email me a sign-in code</button>
            </form>"""
    return f"""
    <html>
    <head>
        <title>Sign in — Rowan</title>
        {APP_HEAD}
        {FONT_LINKS}
        <style>
            * {{ box-sizing: border-box; }}
            body {{
                font-family: 'Poppins', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
                background: #14113A; margin: 0; color: #E6E3FF;
                -webkit-font-smoothing: antialiased;
                display: flex; align-items: center; justify-content: center; min-height: 100vh;
                padding: env(safe-area-inset-top) 16px env(safe-area-inset-bottom);
            }}
            .wrap {{
                width: 100%; max-width: 400px; padding: 32px 28px;
                background: #221D58; border: 1px solid #352F78; border-radius: 18px;
            }}
            .logo {{
                width: 44px; height: 44px; border-radius: 12px;
                background: linear-gradient(135deg, #B45CF0, #FF4F8B);
                display: flex; align-items: center; justify-content: center;
                color: white; font-size: 24px; margin-bottom: 20px;
                box-shadow: 0 0 24px rgba(180,92,240,0.4);
            }}
            h1 {{ color: #FFFFFF; margin: 0 0 8px; font-size: 22px; font-weight: 600; letter-spacing: -0.3px; }}
            p {{ color: #9993D0; margin: 0 0 24px; font-size: 14px; line-height: 1.5; }}
            label {{ display: block; font-size: 11px; color: #847FC0; margin-bottom: 7px; text-transform: uppercase; letter-spacing: 0.5px; }}
            input {{
                width: 100%; padding: 13px 14px; background: #14113A;
                border: 1px solid #352F78; border-radius: 10px; font-size: 16px;
                color: #E6E3FF; font-family: inherit;
            }}
            input.code {{ font-size: 28px; letter-spacing: 10px; text-align: center; font-weight: 600; }}
            input:focus {{ outline: none; border-color: #B45CF0; }}
            button {{
                width: 100%; background: #B45CF0; color: white; border: none;
                padding: 14px; border-radius: 10px; font-size: 16px; font-weight: 500;
                cursor: pointer; margin-top: 18px; font-family: inherit; transition: opacity 0.15s ease;
            }}
            button.ghost {{ background: none; color: #9993D0; margin-top: 8px; font-size: 14px; }}
            button:hover {{ opacity: 0.9; }}
            .note {{ padding: 12px 16px; border-radius: 10px; margin-bottom: 16px; font-size: 14px; }}
            .note.bad {{ background: rgba(255,92,138,0.12); color: #FF5C8A; }}
        </style>
    </head>
    <body>
        <div class='wrap'>
            <div class='logo brand-logo'><img src='/static/apple-touch-icon.png?v=2' alt='Rowan'></div>
            {body}
        </div>
    </body>
    </html>"""


LOGIN_EMAIL_COOKIE = "rowan_login_email"


def _home_for(email: str) -> str:
    """James lands on his dashboard; a field PM lands on their project page."""
    return "/" if email == ALLOWED_EMAIL else "/field"


@app.post("/login")
def login_post(email: str = Form(...)):
    email_norm = email.lower().strip()

    if can_sign_in(email_norm):
        token, code = create_login(email_norm)
        link = f"{PUBLIC_BASE_URL}/auth/verify?token={token}"
        try:
            send_magic_link_email(email_norm, link, code)
        except Exception as e:
            print(f"[login] failed to send sign-in email to {email_norm}: {e}")

    # Same answer either way, so the page never reveals which emails are allowed.
    # The code page needs to know whose code it is checking.
    response = RedirectResponse(url="/login?sent=1", status_code=303)
    response.set_cookie(LOGIN_EMAIL_COOKIE, email_norm, max_age=900, httponly=True,
                        secure=True, samesite="lax")
    return response


@app.post("/login/code")
def login_code(request: Request, code: str = Form(...)):
    who = (request.cookies.get(LOGIN_EMAIL_COOKIE) or ALLOWED_EMAIL).lower().strip()
    email = verify_login_code(who, code) if can_sign_in(who) else None
    if not email:
        return RedirectResponse(url="/login?sent=1&err=1", status_code=303)
    response = RedirectResponse(url=_home_for(email), status_code=303)
    _set_session_cookie(response, email)
    response.delete_cookie(LOGIN_EMAIL_COOKIE)
    return response


@app.get("/auth/verify")
def auth_verify(token: str):
    email = consume_magic_link_token(token)
    if not email or not can_sign_in(email):
        return HTMLResponse(
            "<html><body style='font-family:Poppins,Arial,sans-serif;padding:40px;background:#14113A;color:#E6E3FF;'>"
            "<h2>Link invalid or expired</h2>"
            "<p>Magic links are valid for 15 minutes and can only be used once.</p>"
            "<p><a href='/login' style='color:#B45CF0;'>Request a new link</a></p>"
            "</body></html>",
            status_code=400,
        )

    response = RedirectResponse(url=_home_for(email), status_code=303)
    _set_session_cookie(response, email)
    return response


@app.post("/logout")
def logout():
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE_NAME)
    return response


# ============================================================
# EXISTING ROUTES (gated by require_auth)
# ============================================================

@app.post("/complete/{task_id}")
def complete_task(task_id: int, request: Request, email: str = Depends(require_auth)):
    import register as reg
    reg.complete_task(task_id)          # also completes the Outlook flag, if it came from one
    back = request.headers.get("referer") or "/tasks"
    return RedirectResponse(url=back, status_code=303)


@app.post("/tasks/add")
def add_task_from_dashboard(
    request: Request,
    description: str = Form(...),
    project_id: int = Form(0),
    due_date: str = Form(""),
    waiting_on: str = Form(""),
    priority: str = Form("medium"),
    blocking: str = Form(""),
    milestone_id: int = Form(0),
    back: str = Form("/tasks"),
    email: str = Depends(require_auth),
):
    """Add a task straight from the Dashboard tab. Blank due date = the 7-day default;
    filling in 'Waiting on' files it as something someone else owes you."""
    import register as reg
    desc = description.strip()
    if not back.startswith("/") or back.startswith("//"):
        back = "/tasks"
    if not desc:
        return RedirectResponse(url=back, status_code=303)
    result = reg.add_task(
        desc,
        project_id=project_id or None,
        due_date=due_date or None,
        waiting_on=waiting_on.strip() or None,
        blocking=bool(blocking),
        priority=priority,
        source="dashboard",
    )
    if milestone_id and project_id:
        reg.set_task_group(result["id"], milestone_id)
    sep = "&" if "?" in back else "?"
    return RedirectResponse(url=f"{back}{sep}added={result['id']}", status_code=303)


@app.post("/snooze/{task_id}")
def snooze_task(task_id: int, request: Request, email: str = Depends(require_auth)):
    """Push a task's due date 3 days (from today, if it's already late)."""
    from datetime import timedelta
    import register as reg
    t = reg.get_task(task_id)
    if t and t["status"] == "open":
        reg.update_task(task_id, due_date=max(reg.today(), t["due_date"] or reg.today()) + timedelta(days=3))
    return RedirectResponse(url=request.headers.get("referer") or "/tasks", status_code=303)


@app.post("/reopen/{task_id}")
def reopen_task(task_id: int, email: str = Depends(require_auth)):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE tasks SET status = 'open', completed_at = NULL, last_touched_at = NOW() WHERE id = %s",
                (task_id,))
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/tasks", status_code=303)


def _safe_back(back: str, default: str = "/tasks#register") -> str:
    back = (back or "").strip()
    return back if back.startswith("/") and not back.startswith("//") else default


@app.get("/task/{task_id}", response_class=HTMLResponse)
def task_page(task_id: int, back: str = "", saved: int = 0, err: str = "", email: str = Depends(require_auth)):
    """One task: its progress log and the add-update form."""
    import register as reg
    import task_log
    t = reg.get_task(task_id)
    if not t:
        return RedirectResponse(url="/tasks#register", status_code=303)
    errors = {"empty": "Write what happened, or pick Waiting on, Push date or Done."}
    body = task_log.page(t, reg.get_updates(task_id), back=_safe_back(back),
                         error=errors.get(err, ""), saved=bool(saved))
    groups = reg.project_groups(t.get("project_id"))
    if groups:
        opts = "<option value='0'>No group</option>" + "".join(
            f"<option value='{g['id']}'{' selected' if g['id'] == t.get('milestone_id') else ''}>"
            f"{_html.escape(g['name'])}</option>" for g in groups)
        body += f"""
        <form method='post' action='/task/{task_id}/group' class='group-form'>
            <input type='hidden' name='back' value='{_html.escape(_safe_back(back))}'>
            <label><i class='ti ti-folders'></i> Group</label>
            <select name='milestone_id' onchange='this.form.submit()'>{opts}</select>
        </form>"""
    return f"""
    <html>
    {page_head(_html.escape(t["description"] or "Task") + " · Rowan")}
    <body>
    <style>{command_center.CSS}{task_log.CSS}
        .group-form {{ display:flex; align-items:center; gap:10px; margin:18px 0; color:#9993D0; font-size:14px; }}
        .group-form select {{ width:auto; }}
    </style>
        {header_html(email, "dashboard")}
        <div class='container'>{body}</div>
    </body>
    </html>"""


@app.post("/task/{task_id}/update")
def task_add_update(
    task_id: int,
    body: str = Form(""),
    action: str = Form(""),
    waiting_on: str = Form(""),
    due_date: str = Form(""),
    back: str = Form(""),
    email: str = Depends(require_auth),
):
    """Log progress; optionally hand it off (waiting), take it back, push the date or close it."""
    from urllib.parse import quote
    import register as reg
    back = _safe_back(back)
    if action == "push" and not due_date:
        due_date = None            # add_update pushes 3 days when no date is picked
    saved = reg.add_update(task_id, body=body, source="dashboard", action=action or None,
                           waiting_on=waiting_on, due_date=due_date)
    if not saved:
        return RedirectResponse(url=f"/task/{task_id}?err=empty&back={quote(back)}", status_code=303)
    return RedirectResponse(url=f"/task/{task_id}?saved=1&back={quote(back)}", status_code=303)


@app.post("/task/{task_id}/group")
def task_set_group(task_id: int, milestone_id: int = Form(0), back: str = Form(""),
                   email: str = Depends(require_auth)):
    """Move a task into another group of its project (0 = no group)."""
    from urllib.parse import quote
    import register as reg
    reg.set_task_group(task_id, milestone_id or None)
    return RedirectResponse(url=f"/task/{task_id}?saved=1&back={quote(_safe_back(back))}", status_code=303)


@app.post("/task/{task_id}/update/{update_id}/delete")
def task_delete_update(task_id: int, update_id: int, request: Request, email: str = Depends(require_auth)):
    import register as reg
    reg.delete_update(update_id)
    return RedirectResponse(url=request.headers.get("referer") or f"/task/{task_id}", status_code=303)


# ============================================================
# LEADS ROUTES
# ============================================================

LEAD_STAGES = ["New", "Contacted", "Qualified", "Proposal", "Won", "Lost"]


@app.post("/leads/add")
def add_lead(
    name: str = Form(...),
    contact: str = Form(""),
    value: float = Form(0),
    status: str = Form("New"),
    source: str = Form(""),
    email: str = Depends(require_auth),
):
    if status not in LEAD_STAGES:
        status = "New"
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO leads (name, contact, value, status, source)
           VALUES (%s, %s, %s, %s, %s)""",
        (name.strip(), contact.strip() or None, value or 0, status, source.strip() or None),
    )
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/leads", status_code=303)


@app.post("/leads/{lead_id}/status")
def update_lead_status(
    lead_id: int,
    status: str = Form(...),
    email: str = Depends(require_auth),
):
    if status not in LEAD_STAGES:
        raise HTTPException(status_code=400, detail="Invalid status")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE leads SET status = %s WHERE id = %s", (status, lead_id))
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/leads", status_code=303)


@app.post("/leads/{lead_id}/delete")
def delete_lead(lead_id: int, email: str = Depends(require_auth)):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM leads WHERE id = %s", (lead_id,))
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/leads", status_code=303)


@app.get("/leads", response_class=HTMLResponse)
def leads_page(filter: str = "all", email: str = Depends(require_auth)):
    conn = get_connection()
    cur = conn.cursor()

    if filter in LEAD_STAGES:
        cur.execute(
            """SELECT id, name, contact, value, status, source
               FROM leads WHERE status = %s
               ORDER BY updated_at DESC""",
            (filter,),
        )
    else:
        cur.execute(
            """SELECT id, name, contact, value, status, source
               FROM leads
               ORDER BY updated_at DESC"""
        )
    leads = cur.fetchall()

    # Pipeline metrics
    cur.execute("""
        SELECT
            COUNT(*),
            COALESCE(SUM(value) FILTER (WHERE status NOT IN ('Won','Lost')), 0),
            COALESCE(SUM(value) FILTER (WHERE status = 'Won'), 0),
            COUNT(*) FILTER (WHERE status = 'Won'),
            COUNT(*) FILTER (WHERE status IN ('Won','Lost'))
        FROM leads
    """)
    total, open_val, won_val, won_count, closed_count = cur.fetchone()
    win_rate = round(won_count / closed_count * 100) if closed_count else 0

    cur.close()
    conn.close()

    # Stage accent colors (dark-theme tuned)
    stage_colors = {
        "New": "#ABA6DD", "Contacted": "#B45CF0", "Qualified": "#a974f5",
        "Proposal": "#f5a623", "Won": "#2bd4a0", "Lost": "#FF5C8A",
    }

    # Stage filter buttons
    filter_btns = "<a href='/leads' class='filter-btn {}'>All</a>".format(
        "active" if filter == "all" else ""
    )
    for s in LEAD_STAGES:
        active = "active" if filter == s else ""
        filter_btns += f"<a href='/leads?filter={s}' class='filter-btn {active}'>{s}</a>"

    rows_html = ""
    for l in leads:
        lid, lname, lcontact, lvalue, lstatus, lsource = l
        color = stage_colors.get(lstatus, "#ABA6DD")
        # status dropdown that submits on change
        opts = "".join(
            f"<option value='{s}'{' selected' if s == lstatus else ''}>{s}</option>"
            for s in LEAD_STAGES
        )
        rows_html += f"""
        <tr>
            <td><strong style='color:#F3F1FF;'>{lname}</strong></td>
            <td style='color:#ABA6DD;'>{lcontact or '—'}</td>
            <td style='color:#ABA6DD;'>{lsource or '—'}</td>
            <td style='color:#F3F1FF;'>${float(lvalue or 0):,.0f}</td>
            <td>
                <form method='post' action='/leads/{lid}/status' style='display:inline'>
                    <select name='status' onchange='this.form.submit()'
                        style='font-family:inherit;border:none;background:{color}1f;color:{color};padding:6px 12px;border-radius:8px;font-size:12px;font-weight:500;cursor:pointer;'>
                        {opts}
                    </select>
                </form>
            </td>
            <td>
                <form method='post' action='/leads/{lid}/delete' style='display:inline'
                    onsubmit='return confirm("Delete this lead?");'>
                    <button type='submit' class='btn btn-delete'>
                        <i class='ti ti-trash'></i> Delete
                    </button>
                </form>
            </td>
        </tr>"""

    if not rows_html:
        rows_html = "<tr><td colspan='6' class='empty'>No leads yet — add one above.</td></tr>"

    add_options = "".join(f"<option value='{s}'>{s}</option>" for s in LEAD_STAGES)

    return f"""
    <html>
    {page_head("Leads — Rowan")}
    <body>
        {header_html(email, "leads")}
        <div class='container'>
            <div class='section-title'>Pipeline</div>
            <div class='cards'>
                <div class='stat-card'><div class='number'>{total}</div><div class='label'>Total Leads</div></div>
                <div class='stat-card'><div class='number'>${float(open_val):,.0f}</div><div class='label'>Open Pipeline</div></div>
                <div class='stat-card'><div class='number green'>${float(won_val):,.0f}</div><div class='label'>Won Value</div></div>
                <div class='stat-card'><div class='number'>{win_rate}%</div><div class='label'>Win Rate</div></div>
            </div>

            <div class='section-title'>Add a lead</div>
            <form method='post' action='/leads/add' class='add-form'>
                <div><label>Company / name</label><input type='text' name='name' required></div>
                <div><label>Contact</label><input type='text' name='contact'></div>
                <div><label>Value ($)</label><input type='number' name='value' min='0' step='100' value='0'></div>
                <div><label>Stage</label><select name='status'>{add_options}</select></div>
                <div><label>Source</label><input type='text' name='source'></div>
                <button type='submit'>+ Add lead</button>
            </form>

            <div class='section-title'>All leads</div>
            <div class='filters'>{filter_btns}</div>
            <table>
                <tr>
                    <th>Name</th><th>Contact</th><th>Source</th><th>Value</th><th>Stage</th><th></th>
                </tr>
                {rows_html}
            </table>
        </div>
    </body>
    </html>"""


# ============================================================
# EMAIL REPLY APPROVAL ROUTES
# ============================================================
# Rowan drafts replies to inbox mail; nothing is sent until James
# clicks Approve & Send on this page.

URGENCY_COLORS = {"high": "#FF5C8A", "normal": "#B45CF0", "low": "#ABA6DD"}


def _fetch_drafts(status: str, limit: int = 50):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT id, from_name, from_email, subject, received_at, body_preview,
                  draft_body, rationale, urgency, status, decided_at, error
             FROM email_drafts
            WHERE status = %s
            ORDER BY received_at DESC NULLS LAST
            LIMIT %s""",
        (status, limit),
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


@app.post("/emails/scan")
def emails_scan(email: str = Depends(require_auth)):
    try:
        run_reply_draft_pass()
    except Exception as e:
        print(f"[dashboard] Inbox scan failed: {e}")
        return RedirectResponse(url=f"/emails?err={quote_plus(str(e)[:200])}", status_code=303)

    # Behave like the scheduled pass: push the first draft to James for
    # approval. A messaging failure must not fail the scan itself.
    try:
        from approvals import notify_next_email_draft
        notify_next_email_draft()
    except Exception as e:
        print(f"[dashboard] Could not send the first draft for approval: {e}")

    return RedirectResponse(url="/emails", status_code=303)


@app.post("/emails/{draft_id}/send")
def emails_send(
    draft_id: int,
    body: str = Form(...),
    reply_all: str = Form(""),
    email: str = Depends(require_auth),
):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT graph_message_id, status FROM email_drafts WHERE id = %s",
        (draft_id,),
    )
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        raise HTTPException(status_code=404, detail="Draft not found")

    graph_message_id, status = row
    if status != "pending":
        cur.close()
        conn.close()
        return RedirectResponse(url="/emails", status_code=303)

    body = (body or "").strip()
    if not body:
        cur.close()
        conn.close()
        return RedirectResponse(
            url="/emails?err=" + quote_plus("Draft was empty — nothing sent."),
            status_code=303,
        )

    try:
        sent_id = send_reply(graph_message_id, body, reply_all=bool(reply_all))
    except Exception as e:
        cur.execute(
            "UPDATE email_drafts SET draft_body = %s, error = %s WHERE id = %s",
            (body, str(e)[:500], draft_id),
        )
        conn.commit()
        cur.close()
        conn.close()
        return RedirectResponse(
            url="/emails?err=" + quote_plus(f"Send failed: {str(e)[:180]}"),
            status_code=303,
        )

    cur.execute(
        """UPDATE email_drafts
              SET status = 'sent', draft_body = %s, sent_message_id = %s,
                  decided_at = NOW(), error = NULL
            WHERE id = %s""",
        (body, sent_id, draft_id),
    )
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/emails?ok=1", status_code=303)


@app.post("/emails/{draft_id}/discard")
def emails_discard(draft_id: int, email: str = Depends(require_auth)):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE email_drafts SET status = 'discarded', decided_at = NOW() WHERE id = %s",
        (draft_id,),
    )
    conn.commit()
    cur.close()
    conn.close()
    return RedirectResponse(url="/emails", status_code=303)


@app.get("/emails", response_class=HTMLResponse)
def emails_page(ok: int = 0, err: str = "", email: str = Depends(require_auth)):
    try:
        ensure_email_schema()
    except Exception as e:
        print(f"[dashboard] email_drafts schema check failed: {e}")

    pending = _fetch_drafts("pending")
    recent_sent = _fetch_drafts("sent", limit=10)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT
            COUNT(*) FILTER (WHERE status = 'pending'),
            COUNT(*) FILTER (WHERE status = 'sent' AND decided_at::date = CURRENT_DATE),
            COUNT(*) FILTER (WHERE status = 'skipped' AND created_at::date = CURRENT_DATE)
        FROM email_drafts
    """)
    n_pending, n_sent_today, n_skipped_today = cur.fetchone()
    cur.close()
    conn.close()

    banner = ""
    if err:
        banner = (
            "<div style='background:rgba(255,92,138,0.12);color:#FF5C8A;padding:14px 18px;"
            "border-radius:10px;margin-bottom:18px;font-size:14px;'>"
            f"{_html.escape(err)}</div>"
        )
    elif ok:
        banner = (
            "<div style='background:rgba(43,212,160,0.12);color:#2bd4a0;padding:14px 18px;"
            "border-radius:10px;margin-bottom:18px;font-size:14px;'>"
            "Reply sent — it's in your Outlook Sent Items.</div>"
        )

    cards = ""
    for d in pending:
        (did, fname, femail, subj, received, preview, draft_body,
         rationale, urgency, _status, _decided, err_note) = d
        color = URGENCY_COLORS.get(urgency or "normal", "#B45CF0")
        received_s = received.strftime("%b %d, %-I:%M %p") if received else "—"
        retry_note = ""
        if err_note:
            retry_note = (
                "<div style='color:#FF5C8A;font-size:12px;margin-bottom:10px;'>"
                f"Last send attempt failed: {_html.escape(err_note[:200])}</div>"
            )
        cards += f"""
        <div style='background:#221D58;border:1px solid #352F78;border-radius:14px;padding:20px;margin-bottom:16px;'>
            <div style='display:flex;justify-content:space-between;align-items:flex-start;gap:16px;margin-bottom:6px;'>
                <div>
                    <div style='font-size:15px;font-weight:600;color:#F3F1FF;'>{_html.escape(subj or "(no subject)")}</div>
                    <div style='font-size:13px;color:#ABA6DD;margin-top:4px;'>
                        {_html.escape(fname or "")} &lt;{_html.escape(femail or "")}&gt; · {received_s}
                    </div>
                </div>
                <span class='pill' style='background:{color}1f;color:{color};white-space:nowrap;'>{_html.escape((urgency or "normal").title())}</span>
            </div>

            <div style='font-size:12px;color:#847FC0;margin:12px 0 14px;font-style:italic;'>
                {_html.escape(rationale or "")}
            </div>

            <details style='margin-bottom:14px;'>
                <summary style='cursor:pointer;font-size:12px;color:#9993D0;'>Original message</summary>
                <div style='margin-top:10px;padding:14px;background:#14113A;border:1px solid #352F78;border-radius:10px;font-size:13px;color:#ABA6DD;white-space:pre-wrap;line-height:1.55;'>{_html.escape(preview or "")}</div>
            </details>

            {retry_note}

            <form method='post' action='/emails/{did}/send'>
                <label style='display:block;font-size:11px;color:#847FC0;margin-bottom:6px;text-transform:uppercase;letter-spacing:0.5px;'>Rowan's draft — edit before sending</label>
                <textarea name='body' rows='9' style="width:100%;font-family:'Poppins',sans-serif;font-size:14px;line-height:1.6;padding:14px;background:#14113A;border:1px solid #352F78;border-radius:10px;color:#E6E3FF;resize:vertical;">{_html.escape(draft_body or "")}</textarea>
                <div style='display:flex;align-items:center;gap:14px;margin-top:12px;flex-wrap:wrap;'>
                    <button type='submit' class='btn btn-done' style='padding:9px 16px;font-size:13px;'>
                        <i class='ti ti-send'></i> Approve &amp; send
                    </button>
                    <label style='font-size:12px;color:#ABA6DD;display:flex;align-items:center;gap:6px;cursor:pointer;'>
                        <input type='checkbox' name='reply_all' value='1'> Reply all
                    </label>
                </div>
            </form>

            <form method='post' action='/emails/{did}/discard' style='margin-top:10px;'
                  onsubmit='return confirm("Discard this draft?");'>
                <button type='submit' class='btn btn-reopen' style='padding:9px 16px;font-size:13px;'>
                    <i class='ti ti-x'></i> Discard
                </button>
            </form>
        </div>"""

    if not cards:
        cards = (
            "<div style='background:#221D58;border:1px solid #352F78;border-radius:14px;'>"
            "<div class='empty'>Nothing waiting on you. Scan the inbox to look for new mail.</div></div>"
        )

    sent_rows = ""
    for s in recent_sent:
        (_sid, sfname, sfemail, ssubj, _sreceived, _sprev,
         sbody, _srat, _surg, _sstatus, sdecided, _serr) = s
        when = sdecided.strftime("%b %d, %-I:%M %p") if sdecided else "—"
        sent_rows += f"""
        <tr>
            <td style='color:#ABA6DD;'>{when}</td>
            <td><strong style='color:#F3F1FF;'>{_html.escape(sfname or sfemail or "")}</strong></td>
            <td style='color:#ABA6DD;'>{_html.escape(ssubj or "")}</td>
            <td style='color:#847FC0;'>{_html.escape((sbody or "")[:90])}{"…" if len(sbody or "") > 90 else ""}</td>
        </tr>"""
    if not sent_rows:
        sent_rows = "<tr><td colspan='4' class='empty'>No replies sent yet.</td></tr>"

    return f"""
    <html>
    {page_head("Email — Rowan")}
    <body>
        {header_html(email, "emails")}
        <div class='container'>
            {banner}
            <div class='section-title'>Inbox</div>
            <div class='cards'>
                <div class='stat-card'><div class='number'>{n_pending}</div><div class='label'>Awaiting You</div></div>
                <div class='stat-card'><div class='number green'>{n_sent_today}</div><div class='label'>Sent Today</div></div>
                <div class='stat-card'><div class='number'>{n_skipped_today}</div><div class='label'>Filtered Today</div></div>
            </div>

            <form method='post' action='/emails/scan' style='margin:20px 0 4px;'>
                <button type='submit' style="font-family:inherit;background:#B45CF0;color:white;border:none;padding:10px 20px;border-radius:8px;cursor:pointer;font-size:14px;font-weight:500;">
                    <i class='ti ti-refresh'></i> Scan inbox now
                </button>
                <span style='font-size:12px;color:#847FC0;margin-left:12px;'>Runs automatically at 8:15am and 1pm on weekdays. Only mail addressed directly to you.</span>
            </form>

            <div class='section-title'>Drafts awaiting approval</div>
            {cards}

            <div class='section-title'>Recently sent</div>
            <table>
                <tr><th>When</th><th>To</th><th>Subject</th><th>Reply</th></tr>
                {sent_rows}
            </table>
        </div>
    </body>
    </html>"""


@app.get("/tasks", response_class=HTMLResponse)
def home(filter: str = "open", project: int = 0, ball: str = "", added: int = 0, group: int = 0,
         email: str = Depends(require_auth)):
    """
    The action-item register. Open view = ranked (overdue, due in 48h, blocking,
    stale waiting-on, rest). ?project=<id> narrows it to one project's register;
    ?ball=me|waiting splits your to-dos from what others owe you.
    """
    import register as reg
    reg.ensure_register_schema()
    esc = _html.escape

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, status, rag_status FROM projects ORDER BY name")
    projects = cur.fetchall()
    cur.execute("SELECT COUNT(*) FROM tasks WHERE status = 'open'")
    open_count = cur.fetchone()[0]
    cc_data = command_center.gather(cur, reg.today())

    if filter == "open":
        tasks = reg.get_register(project=project or None, ball=ball or None)
    else:
        sql = """SELECT t.id, t.description, t.due_date, t.priority, t.status, p.name AS project,
                        COALESCE(t.ball_in_court, 'me') AS ball_in_court, t.waiting_on,
                        COALESCE(t.blocking, FALSE) AS blocking, t.source_url, NULL::int AS tier,
                        t.milestone_id
                   FROM tasks t LEFT JOIN projects p ON t.project_id = p.id WHERE TRUE"""
        params = []
        if filter == "complete":
            sql += " AND t.status = 'complete'"
        if project:
            sql += " AND t.project_id = %s"
            params.append(project)
        if ball:
            sql += " AND COALESCE(t.ball_in_court, 'me') = %s"
            params.append(ball)
        sql += " ORDER BY t.status ASC, t.completed_at DESC NULLS LAST, t.due_date ASC NULLS LAST LIMIT 300"
        cur.execute(sql, params)
        cols = [c.name for c in cur.description]
        tasks = [dict(zip(cols, r)) for r in cur.fetchall()]
    cur.close()
    conn.close()

    # Task groups (milestones) for the selected project: chips to filter, headers to section the list.
    groups = reg.project_groups(project) if project else []
    group_names = {g["id"]: g["name"] for g in groups}
    if group not in group_names:
        group = 0
    if group:
        tasks = [t for t in tasks if t.get("milestone_id") == group]
    elif groups:
        order = {g["id"]: i for i, g in enumerate(groups)}
        tasks = sorted(tasks, key=lambda t: order.get(t.get("milestone_id"), len(order)))  # stable

    rag_colors = {"green": "#2bd4a0", "amber": "#f5a623", "red": "#FF5C8A"}
    tier_colors = {1: "#FF5C8A", 2: "#f5a623", 3: "#c792ea", 4: "#4FD1E8", 5: "#ABA6DD"}

    open_active = ("outline:2px solid #FF8FC4;"
                   if filter == "open" and not project and not ball else "")

    def link(**kw):
        q = {"filter": filter, "project": project, "ball": ball, "group": group}
        q.update(kw)
        if "project" in kw:
            q["group"] = kw.get("group", 0)
        return "/tasks?" + "&".join(f"{k}={v}" for k, v in q.items() if v not in ("", 0, None))

    projects_html = ""
    for p in projects:
        color = rag_colors.get(p[3], "#ABA6DD")
        rag_label = str(p[3]).upper() if p[3] else "NO STATUS"
        active = "outline:2px solid #FF8FC4;" if project == p[0] else ""
        projects_html += f"""
        <a href='{link(project=p[0])}' class='card' style='text-decoration:none;color:inherit;{active}'>
            <div class='rag-bar' style='background:{color};'></div>
            <h3>{esc(p[1] or '')}</h3>
            <span class='rag-pill' style='color:{color};background:{color}1f;'>● {rag_label}</span>
            <p class='meta'>{esc(p[2] or '')}</p>
        </a>"""

    from urllib.parse import quote
    import task_log
    latest = reg.latest_updates([t["id"] for t in tasks])
    back_q = quote(link() + "#register")

    tasks_html = ""
    cards_html = ""
    current_group = object()
    for t in tasks:
        if groups and not group and t.get("milestone_id") != current_group:
            current_group = t.get("milestone_id")
            gname = esc(group_names.get(current_group, "No group"))
            gcount = sum(1 for x in tasks if x.get("milestone_id") == current_group)
            tasks_html += (f"<tr class='group-row'><td colspan='7'><i class='ti ti-folder'></i> "
                           f"{gname} <span>({gcount})</span></td></tr>")
            cards_html += f"<div class='group-head'><i class='ti ti-folder'></i> {gname} <span>({gcount})</span></div>"
        task_url = f"/task/{t['id']}?back={back_q}"
        last_html = task_log.latest_line(latest.get(t["id"]), t["id"]).replace(
            f"href='/task/{t['id']}'", f"href='{task_url}'")
        is_complete = t["status"] == "complete"
        action_btn = f"""
            <form method='post' action='/reopen/{t["id"]}' style='display:inline'>
                <button type='submit' class='btn btn-reopen'><i class='ti ti-rotate'></i> Reopen</button>
            </form>""" if is_complete else f"""
            <form method='post' action='/complete/{t["id"]}' style='display:inline'>
                <button type='submit' class='btn btn-done'><i class='ti ti-check'></i> Done</button>
            </form>"""
        desc = f"<a class='task-link' href='{task_url}'>{esc(t['description'] or '')}</a>"
        if t.get("source_url"):
            _mtg = t["source_url"].startswith("/meetings/")
            _tgt = "" if _mtg else " target='_blank'"
            _ttl = "Open the meeting" if _mtg else "Open the email"
            _ico = "ti-users-group" if _mtg else "ti-mail"
            desc += (f" <a href='{esc(t['source_url'])}'{_tgt} title='{_ttl}' style='color:#FF8FC4;'>"
                     f"<i class='ti {_ico}'></i></a>")
        if t.get("blocking"):
            desc += " <span style='color:#c792ea;font-size:12px;'>blocking</span>"
        task_text = f"<s>{desc}</s>" if is_complete else desc
        court = (f"Waiting: {esc(t['waiting_on'])}" if t.get("waiting_on") else "Waiting") \
            if t.get("ball_in_court") == "waiting" else "You"
        tier = t.get("tier")
        tier_html = (f"<span class='prio' style='color:{tier_colors[tier]};'>● {reg.TIER_LABELS[tier]}</span>"
                     if tier else "<span style='color:#847FC0;'>—</span>")
        tasks_html += f"""
        <tr class='{"complete" if is_complete else ""}'>
            <td style='color:#9993D0;'>#{t["id"]}</td>
            <td>{task_text}{last_html}</td>
            <td style='color:#9993D0;'>{esc(t.get("project") or "No project")}</td>
            <td style='color:#9993D0;'>{court}</td>
            <td style='color:#9993D0;'>{reg.short_date(t["due_date"]) if t["due_date"] else "—"}</td>
            <td>{tier_html}</td>
            <td style='white-space:nowrap;'><a class='btn btn-log' href='{task_url}'><i class='ti ti-message-plus'></i> Update</a> {action_btn}</td>
        </tr>"""

        # Phone card for the same task
        meta = [esc(t.get("project") or "No project"), court]
        if t["due_date"]:
            meta.append(f"due {reg.short_date(t['due_date'])}")
        color = tier_colors.get(tier, "#4A4396")
        _mtg = (t.get("source_url") or "").startswith("/meetings/")
        _tgt = "" if _mtg else " target='_blank'"
        _ico = "ti-users-group" if _mtg else "ti-mail"
        email_link = (f" <a href='{esc(t['source_url'])}'{_tgt} style='color:#B45CF0;'>"
                      f"<i class='ti {_ico}'></i></a>") if t.get("source_url") else ""
        if is_complete:
            buttons = f"""
                <form method='post' action='/reopen/{t["id"]}'><button class='t-open'><i class='ti ti-rotate'></i> Reopen</button></form>
                <a class='t-log' href='{task_url}'><i class='ti ti-message-2'></i> Log</a>"""
        else:
            buttons = f"""
                <form method='post' action='/complete/{t["id"]}'><button class='t-done'><i class='ti ti-check'></i> Done</button></form>
                <a class='t-log' href='{task_url}'><i class='ti ti-message-plus'></i> Update</a>
                <form method='post' action='/snooze/{t["id"]}'><button class='t-snooze'><i class='ti ti-clock-plus'></i> +3 days</button></form>"""
        tier_line = (f"<div class='t-tier' style='color:{color};'>{reg.TIER_LABELS[tier]}</div>"
                     if tier and tier < 5 else "")
        blocking = " · <span style='color:#c792ea;'>blocking</span>" if t.get("blocking") else ""
        cards_html += f"""
        <div class='tcard {"complete" if is_complete else ""}' style='border-left-color:{color};'>
            <div class='t-top'>
                <div class='t-desc'><a class='task-link' href='{task_url}'>{esc(t["description"] or "")}</a>{email_link}</div>
                <div class='t-id'>#{t["id"]}</div>
            </div>
            <div class='t-meta'>{" · ".join(meta)}{blocking}</div>
            {last_html}
            {tier_line}
            <div class='t-actions'>{buttons}</div>
        </div>"""
    if not tasks:
        tasks_html = "<tr><td colspan='7' class='empty'>Nothing here.</td></tr>"
        cards_html = "<div class='empty'>Nothing here.</div>"

    def chip(label, href, on):
        return f"<a href='{href}' class='filter-btn {'active' if on else ''}'>{label}</a>"

    title = "Master register"
    if project:
        title = next((f"{p[1]} register" for p in projects if p[0] == project), "Project register")
    filters = (chip("Open, ranked", link(filter="open"), filter == "open")
               + chip("Completed", link(filter="complete"), filter == "complete")
               + chip("All", link(filter="all"), filter == "all")
               + "<span class='filter-gap' style='display:inline-block;width:18px;'></span>"
               + chip("Everyone", link(ball=""), not ball)
               + chip("Mine", link(ball="me"), ball == "me")
               + chip("Waiting on others", link(ball="waiting"), ball == "waiting")
               + (chip("All projects", link(project=0), False) if project else ""))
    if groups:
        filters += ("<div class='group-chips'>" + chip("All groups", link(group=0), not group)
                    + "".join(chip(f"{esc(g['name'])} ({g['open']})", link(group=g["id"]), group == g["id"])
                              for g in groups) + "</div>")

    # Quick-add form. Defaults to the project whose register you're looking at.
    active_projects = reg.list_projects(active_only=True)
    if project and not any(p["id"] == project for p in active_projects):
        active_projects += [{"id": p[0], "name": p[1]} for p in projects if p[0] == project]
    project_opts = "<option value='0'>No project</option>" + "".join(
        f"<option value='{p['id']}'{' selected' if p['id'] == project else ''}>{esc(p['name'] or '')}</option>"
        for p in active_projects)
    group_select = ("<div><label>Group</label><select name='milestone_id'><option value='0'>No group</option>"
                    + "".join(f"<option value='{g['id']}'{' selected' if g['id'] == group else ''}>{esc(g['name'])}</option>"
                              for g in groups) + "</select></div>") if groups else ""
    added_note = (f"<div class='added-note'><i class='ti ti-check'></i> Task #{added} added</div>"
                  if added else "")
    add_task_html = f"""
            <details class='add-task'>
                <summary><i class='ti ti-plus'></i> Add a task</summary>
                <form method='post' action='/tasks/add' class='add-form'>
                    <input type='hidden' name='back' value='{esc(link())}'>
                    <div class='f-wide'><label>Task</label>
                        <input type='text' name='description' required autocomplete='off'
                               placeholder='e.g. Send GC the revised bid schedule'></div>
                    <div><label>Project</label><select name='project_id'>{project_opts}</select></div>
                    {group_select}
                    <div><label>Due</label><input type='date' name='due_date'
                         title='Leave blank for {reg.DEFAULT_DUE_DAYS} days out'></div>
                    <div><label>Priority</label><select name='priority'>
                        <option value='high'>High</option>
                        <option value='medium' selected>Medium</option>
                        <option value='low'>Low</option></select></div>
                    <div><label>Waiting on <span class='opt'>(optional)</span></label>
                        <input type='text' name='waiting_on' placeholder='Blank = yours'></div>
                    <div class='f-check'><label><input type='checkbox' name='blocking' value='1'> Blocking</label></div>
                    <button type='submit'><i class='ti ti-plus'></i> Add task</button>
                </form>
                <div class='add-hint'>Blank due date = {reg.DEFAULT_DUE_DAYS} days out.</div>
            </details>"""

    # Files and links saved to the selected project. The newest few show; the rest fold away.
    files_html = ""
    files = reg.project_files(project) if project else []
    if files:
        def file_row(f):
            added = f["created_at"].strftime("%b %d, %Y") if f["created_at"] else ""
            icon = "ti-photo" if f["kind"] == "photo" else "ti-file-text"
            return (f"<a class='pf-row' href='{esc(f['web_url'])}' target='_blank' rel='noopener'>"
                    f"<i class='ti {icon}'></i><span class='pf-name'>{esc(f['file_name'] or 'Untitled')}</span>"
                    f"<span class='pf-date'>{added}</span></a>")
        shown, more = files[:5], files[5:]
        files_html = ("<div class='pfiles'><div class='pf-head'>Files</div>" + "".join(file_row(f) for f in shown)
                      + (f"<details><summary>Show {len(more)} more</summary>"
                         + "".join(file_row(f) for f in more) + "</details>" if more else "") + "</div>")

    today_items = reg.get_register(limit=5)
    cc_html = command_center.render(
        cc_data, today_items, link, selected_project=project, latest=reg.latest_updates([t["id"] for t in today_items]),
        tier_colors=tier_colors, tier_labels=reg.TIER_LABELS, short_date=reg.short_date)

    return f"""
    <html>
    {page_head("Rowan Dashboard")}
    <body>
    <style>
        {command_center.CSS}
        {task_log.CSS}
        .add-task {{ margin: 0 0 18px; }}
        .add-task summary {{
            list-style: none; cursor: pointer; display: inline-flex; align-items: center; gap: 6px;
            background: #B45CF0; color: #fff; padding: 10px 18px; border-radius: 10px;
            font-size: 14px; font-weight: 500; user-select: none;
        }}
        .add-task summary::-webkit-details-marker {{ display: none; }}
        .add-task[open] summary {{ background: #352F78; color: #E6E3FF; margin-bottom: 12px; }}
        .add-task .add-form {{ margin-bottom: 6px; }}
        .add-task .f-wide {{ flex: 1 1 320px; }}
        .add-task .f-wide input {{ width: 100%; box-sizing: border-box; }}
        .add-task .f-check label {{ display: flex; align-items: center; gap: 7px; text-transform: none;
            letter-spacing: 0; font-size: 14px; color: #E6E3FF; padding: 9px 0; margin: 0; }}
        .add-task .f-check input {{ width: auto !important; }}
        .add-task .opt {{ text-transform: none; letter-spacing: 0; }}
        .add-hint {{ font-size: 12px; color: #847FC0; }}
        .group-chips {{ margin-top: 10px; }}
        tr.group-row td {{ background: #2A2563; color: #E6E3FF; font-weight: 600; font-size: 14px; padding: 10px 12px; }}
        tr.group-row span, .group-head span {{ color: #9993D0; font-weight: 400; }}
        .group-head {{ color: #E6E3FF; font-weight: 600; font-size: 15px; margin: 18px 0 8px; }}
        .pfiles {{ background: #2A2563; border-radius: 12px; padding: 12px 16px; margin: 0 0 18px; }}
        .pf-head {{ color: #9993D0; font-size: 13px; margin-bottom: 4px; }}
        .pf-row {{ display: flex; align-items: center; gap: 10px; padding: 8px 0; color: #E6E3FF;
            text-decoration: none; font-size: 14px; }}
        .pf-row:hover .pf-name {{ text-decoration: underline; }}
        .pf-row i {{ color: #FF8FC4; }}
        .pf-name {{ flex: 1; min-width: 0; overflow-wrap: anywhere; }}
        .pf-date {{ color: #9993D0; font-size: 12px; white-space: nowrap; }}
        .pfiles summary {{ cursor: pointer; color: #9993D0; font-size: 13px; padding: 6px 0; }}
        .added-note {{ background: rgba(43,212,160,0.12); color: #2bd4a0; border-radius: 10px;
            padding: 10px 14px; margin: 0 0 14px; font-size: 14px; }}
    </style>
        {header_html(email, "dashboard")}
        <div class='container'>
            {cc_html}
            <div class='section-title' id='register' style='scroll-margin-top:16px;'>{esc(title)} ({len(tasks)})</div>
            {files_html}
            {added_note}
            {add_task_html}
            <div class='filters'>{filters}</div>
            <div class='tcards m-only'>{cards_html}</div>
            <table class='d-only'>
                <tr>
                    <th>#</th>
                    <th>Task</th>
                    <th>Project</th>
                    <th>Court</th>
                    <th>Due</th>
                    <th>Rank</th>
                    <th>Action</th>
                </tr>
                {tasks_html}
            </table>
        </div>
    </body>
    </html>"""



# ============================================================
# OPERATIONS SPHERE
# ============================================================

@app.get("/", response_class=HTMLResponse)
@app.get("/sphere", response_class=HTMLResponse)
def sphere_page(email: str = Depends(require_auth)):
    """Home: the 3D Coastline (projects as towers, today's musts as the lighthouse, inbox buoy, lead boats)."""
    import register as reg
    from datetime import datetime
    conn = get_connection()
    cur = conn.cursor()
    try:
        data = sphere.gather(cur, reg.today())
    finally:
        cur.close()
        conn.close()
    data["inbox"] = sphere.inbox_status()
    try:
        import musts
        data["musts"] = musts.for_page()
    except Exception as e:
        print(f"[home] musts unavailable: {e}")
        data["musts"] = None
    updated = datetime.now(reg.ET).strftime("%-I:%M %p")
    return f"""<!DOCTYPE html>
    <html lang='en'>
    {page_head("Rowan · Home")}
    <body>
        {header_html(email, "sphere")}
        {coastline.render(data, updated)}
    </body>
    </html>"""


# ============================================================
# MUST ACCOMPLISH (JSON, used by the Home page)
# ============================================================

@app.post("/api/task/{task_id}/done")
def api_task_done(task_id: int, email: str = Depends(require_auth)):
    """Close a task from the Home page without leaving it."""
    import register as reg
    t = reg.get_task(task_id)
    if not t:
        return JSONResponse({"ok": False, "error": "That task no longer exists."}, status_code=404)
    if t["status"] == "open":
        reg.complete_task(task_id)      # also completes the Outlook flag, if it came from one
    return JSONResponse({"ok": True})


@app.post("/api/task/{task_id}/push")
def api_task_push(task_id: int, email: str = Depends(require_auth)):
    """Push a task's due date 3 days (from today, if it's already late), same as /snooze."""
    from datetime import timedelta
    import register as reg
    t = reg.get_task(task_id)
    if not t or t["status"] != "open":
        return JSONResponse({"ok": False, "error": "That task isn't open any more."}, status_code=404)
    new_due = max(reg.today(), t["due_date"] or reg.today()) + timedelta(days=3)
    reg.update_task(task_id, due_date=new_due)
    return JSONResponse({"ok": True, "due": new_due.isoformat()})


@app.get("/musts.json")
def musts_json(email: str = Depends(require_auth)):
    import musts
    return JSONResponse(musts.for_page())


@app.post("/musts/add")
async def musts_add(request: Request, email: str = Depends(require_auth)):
    import musts
    body = await request.json()
    task_id = body.get("task_id")
    res = musts.add(title=body.get("title"), task_id=int(task_id) if task_id else None, source="dashboard")
    return JSONResponse({**res, "list": musts.for_page()}, status_code=200 if res.get("ok") else 400)


@app.post("/musts/{must_id}/{action}")
def musts_change(must_id: int, action: str, email: str = Depends(require_auth)):
    import musts
    fn = {"done": musts.complete, "undo": musts.undo, "swap": musts.swap, "remove": musts.remove}.get(action)
    if not fn:
        return JSONResponse({"ok": False, "error": "Unknown action."}, status_code=404)
    res = fn(must_id)
    return JSONResponse({**res, "list": musts.for_page()}, status_code=200 if res.get("ok") else 400)


# ============================================================
# CONTRACTS (Owner-side review / compare / draft / Q&A)
# ============================================================

def _contracts_shell(title: str, body: str, email: str) -> str:
    import contracts_page
    import meetings_page
    return f"""<!DOCTYPE html>
    <html lang='en'>
    {page_head(_html.escape(title) + " · Rowan")}
    <body>
    <style>{command_center.CSS}{meetings_page.CSS}{contracts_page.CSS}</style>
        {header_html(email, "contracts")}
        <div class='container'>{body}</div>
    </body>
    </html>"""


@app.get("/contracts", response_class=HTMLResponse)
def contracts_list(err: str = "", email: str = Depends(require_auth)):
    import contracts
    import contracts_page
    import register as reg
    errors = {"missing": "Upload the contract for a review or comparison, or type what you need for Draft / Question.",
              "start": "Couldn't start that. Try again."}
    body = contracts_page.list_page(contracts.recent(), reg.list_projects(), err=errors.get(err, ""))
    return _contracts_shell("Contracts", body, email)


@app.post("/contracts/new")
def contracts_new(background: BackgroundTasks, mode: str = Form("review"), project: str = Form(""),
                  perspective: str = Form("Owner"), request: str = Form(""),
                  file: Optional[UploadFile] = File(None), email: str = Depends(require_auth)):
    import contracts
    content = file.file.read() if (file is not None and file.filename) else None
    filename = file.filename if content else None
    mime = (file.content_type or "") if content else ""
    if mode not in contracts.MODES:
        mode = "review"
    if (mode in ("review", "compare") and not content) or (mode in ("draft", "question") and not request.strip()):
        return RedirectResponse(url="/contracts?err=missing", status_code=303)
    try:
        rid = contracts.create(mode, project.strip() or None, filename, request.strip(),
                               perspective=perspective or "Owner", source="dashboard")
    except Exception as e:
        print(f"[contracts] create failed: {e}")
        return RedirectResponse(url="/contracts?err=start", status_code=303)
    background.add_task(contracts.run, rid, content, mime, filename)
    return RedirectResponse(url=f"/contracts/{rid}", status_code=303)


@app.get("/contracts/{rid}", response_class=HTMLResponse)
def contracts_view(rid: int, email: str = Depends(require_auth)):
    import contracts
    import contracts_page
    r = contracts.get(rid)
    if not r:
        return RedirectResponse(url="/contracts", status_code=303)
    return _contracts_shell(r["filename"] or "Contracts", contracts_page.view_page(r), email)


@app.get("/contracts/{rid}/status.json")
def contracts_status(rid: int, email: str = Depends(require_auth)):
    import contracts
    r = contracts.get(rid)
    return JSONResponse({"ok": bool(r), "status": r["status"] if r else None})


# ============================================================
# MEETINGS (live notes, recording, transcripts -> minutes + draft tasks)
# ============================================================

def _meeting_shell(title: str, body: str, email: str) -> str:
    import meetings_page
    return f"""<!DOCTYPE html>
    <html lang='en'>
    {page_head(_html.escape(title) + " · Rowan")}
    <body>
    <style>{command_center.CSS}{meetings_page.CSS}</style>
        {header_html(email, "meetings")}
        <div class='container'>{body}</div>
    </body>
    </html>"""


def _int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


@app.get("/meetings", response_class=HTMLResponse)
def meetings_list(err: str = "", email: str = Depends(require_auth)):
    import meetings
    import meetings_page
    import register as reg
    meetings.ensure_schema()
    errors = {"start": "Couldn't start that meeting. Try again."}
    body = meetings_page.list_page(meetings.calendar_today(), meetings.recent(), reg.list_projects(),
                                   err=errors.get(err, ""))
    return _meeting_shell("Meetings", body, email)


@app.post("/meetings/start")
def meetings_start(title: str = Form(""), project_id: str = Form("0"), platform: str = Form(""),
                   attendees: str = Form(""), event_id: str = Form(""), email: str = Depends(require_auth)):
    import meetings
    try:
        mid = meetings.start(title, project_id=_int(project_id) or None, platform=platform,
                             attendees=attendees, event_id=event_id or None)
    except Exception as e:
        print(f"[meetings] start failed: {e}")
        return RedirectResponse(url="/meetings?err=start", status_code=303)
    return RedirectResponse(url=f"/meetings/{mid}", status_code=303)


@app.get("/meetings/{meeting_id}", response_class=HTMLResponse)
def meeting_view(meeting_id: int, email: str = Depends(require_auth)):
    import meetings
    import meetings_page
    import register as reg
    m = meetings.get(meeting_id)
    if not m:
        return RedirectResponse(url="/meetings", status_code=303)
    carry = meetings.carried_items(m)
    items = meetings.proposals(meeting_id) if m["status"] in ("review", "closed") else []
    body = meetings_page.meeting_page(m, items, carry, reg.list_projects())
    return _meeting_shell(m["title"], body, email)


@app.get("/meetings/{meeting_id}/status.json")
def meeting_status(meeting_id: int, email: str = Depends(require_auth)):
    import meetings
    m = meetings.get(meeting_id)
    return JSONResponse({"ok": bool(m), "status": m["status"] if m else None, "error": m and m.get("error")})


@app.post("/meetings/{meeting_id}/meta")
async def meeting_meta(meeting_id: int, request: Request, email: str = Depends(require_auth)):
    import meetings
    b = await request.json()
    meetings.update_meta(meeting_id, title=b.get("title"), project_id=_int(b.get("project_id")),
                         platform=b.get("platform"), attendees=b.get("attendees"))
    return JSONResponse({"ok": True})


@app.post("/meetings/{meeting_id}/notes")
async def meeting_notes(meeting_id: int, request: Request, email: str = Depends(require_auth)):
    import meetings
    b = await request.json()
    ok = meetings.save_notes(meeting_id, b.get("notes") or "")
    return JSONResponse({"ok": ok}, status_code=200 if ok else 404)


@app.post("/meetings/{meeting_id}/audio")
def meeting_audio(meeting_id: int, file: UploadFile = File(...), email: str = Depends(require_auth)):
    import meetings
    try:
        block = meetings.transcribe_chunk(meeting_id, file.file.read(), file.filename or "chunk.webm")
    except Exception as e:
        print(f"[meetings] audio chunk failed: {e}")
        return JSONResponse({"ok": False, "error": str(e)[:200]}, status_code=502)
    return JSONResponse({"ok": True, "block": block})


@app.post("/meetings/{meeting_id}/transcript")
def meeting_transcript(meeting_id: int, text: str = Form(""), file: Optional[UploadFile] = File(None),
                       email: str = Depends(require_auth)):
    import meetings
    try:
        if file is not None and file.filename:
            content = meetings.text_from_file(file.filename, file.file.read())
            n = meetings.add_transcript_text(meeting_id, content, label=f"Transcript: {file.filename}")
        else:
            n = meetings.add_transcript_text(meeting_id, text, label="Transcript")
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)[:200]}, status_code=400)
    return JSONResponse({"ok": True, "chars": n})


@app.post("/meetings/{meeting_id}/end")
def meeting_end(meeting_id: int, background: BackgroundTasks, email: str = Depends(require_auth)):
    import meetings
    if not meetings.end(meeting_id):
        return JSONResponse({"ok": False, "error": "There are no notes or transcript to work from yet."},
                            status_code=400)
    background.add_task(meetings.process, meeting_id)
    return JSONResponse({"ok": True})


@app.post("/meetings/{meeting_id}/items/{proposal_id}")
async def meeting_item(meeting_id: int, proposal_id: int, request: Request, email: str = Depends(require_auth)):
    import meetings
    b = await request.json()
    action = b.get("action")
    if action == "drop":
        ok = meetings.drop(meeting_id, proposal_id)
        return JSONResponse({"ok": bool(ok)}, status_code=200 if ok else 409)
    if action != "approve":
        return JSONResponse({"ok": False, "error": "Unknown action."}, status_code=400)
    meetings.edit_proposal(meeting_id, proposal_id, description=b.get("description"),
                           project_id=_int(b.get("project_id")), due_date=b.get("due_date") or None,
                           owner=b.get("owner", ""))
    task_id = meetings.approve(meeting_id, proposal_id)
    if not task_id:
        return JSONResponse({"ok": False, "error": "That item was already handled (maybe in Telegram)."},
                            status_code=409)
    return JSONResponse({"ok": True, "task_id": task_id})


@app.post("/meetings/{meeting_id}/carried/{task_id}")
async def meeting_carried(meeting_id: int, task_id: int, request: Request, email: str = Depends(require_auth)):
    import json as _json
    import meetings
    b = await request.json()
    action = b.get("action")
    if action == "skip":
        m = meetings.get(meeting_id)
        if m:
            meetings._set(meeting_id, carried=_json.dumps([c for c in m["carried"] if c.get("task_id") != task_id]))
        return JSONResponse({"ok": True})
    ok = meetings.apply_carried(meeting_id, task_id, "done" if action == "done" else "note", b.get("note") or "")
    return JSONResponse({"ok": ok}, status_code=200 if ok else 404)


@app.post("/meetings/{meeting_id}/{action}")
def meeting_action(meeting_id: int, action: str, email: str = Depends(require_auth)):
    import meetings
    fn = {"close": meetings.close, "reopen": meetings.reopen, "delete": meetings.delete}.get(action)
    if not fn:
        return JSONResponse({"ok": False, "error": "Unknown action."}, status_code=404)
    fn(meeting_id)
    return JSONResponse({"ok": True})


# ============================================================
# Exception handler so require_auth's 307 redirects actually redirect
# ============================================================

@app.exception_handler(HTTPException)
async def auth_redirect_handler(request: Request, exc: HTTPException):
    if exc.status_code == 307 and "Location" in (exc.headers or {}):
        return RedirectResponse(url=exc.headers["Location"], status_code=307)
    raise exc


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
