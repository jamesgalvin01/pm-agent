"""
goals_page.py: the Goals page (/goals): the year's company goals, one card each.

render() takes the dict from goals.for_page() and the script below draws from
it, so adding, updating and checking off goals doesn't reload the page. Saves go
to the JSON routes in dashboard.py, which send the fresh list back.
"""
import json


def render(data: dict) -> str:
    return TEMPLATE.replace("__DATA__", json.dumps(data).replace("</", "<\\/"))


TEMPLATE = r"""
<div class='pj-top'>
    <div><h1 id='gTitle'>Company goals</h1><p class='pj-sum' id='gSum'></p></div>
    <div class='g-tools'><div class='pj-seg' id='gYears' hidden></div><button class='g-btn' id='gNew'><i class='ti ti-plus'></i> Add a goal</button></div>
</div>
<p class='g-msg' id='gMsg' role='alert'></p>
<div class='g-list' id='gList'></div>
<script type='application/json' id='gData'>__DATA__</script>
<script>
(function(){
const $ = id => document.getElementById(id);
const esc = s => String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const KINDS = [["reach","Reach a number"],["build","Build up, checked each quarter"],["limit","Stay at or under a number"]];
const STATES = {met:"Met", missed:"Missed", next:"Next", later:"Later"};
let GOALS = JSON.parse($("gData").textContent), open = null;      // open: the goal being edited, "new", or null

const num = (v, unit) => (unit === "$" ? "$" : "") + v.toLocaleString("en-US", {maximumFractionDigits:2}) + (unit === "%" ? "%" : "");
const shortNum = (v, unit) => v >= 1e6 ? num(v/1e6, unit) + "M" : v >= 1e4 && unit === "$" ? num(v/1e3, unit) + "K" : num(v, unit);
const day = d => { const [y,m,dd] = d.split("-"); return `${MON[+m-1]} ${+dd}${+y === GOALS.year ? "" : ", " + y}`; };
const form = () => $("gList").querySelector("form");
const say = text => { (form() ? form().querySelector(".g-msg") : $("gMsg")).textContent = text; };

function formHtml(g, typed){
  const v = typed || {title:"", kind:"reach", target:"", progress:"", due:"", q1:"", q2:"", q3:"", year:GOALS.year,
    ...(g && {title:g.title, kind:g.kind, target:g.target==null ? "" : num(g.target, g.unit), progress:g.progress==null ? "" : num(g.progress, g.unit), due:g.due||"",
      ...Object.fromEntries(g.quarters.map((q,i) => ["q"+(i+1), q==null ? "" : num(q, g.unit)]))})};
  const field = (label, name, extra, cls) => `<label class="${cls||""}">${label}<input name="${name}" value="${esc(v[name])}" autocomplete="off" ${extra||""}></label>`;
  return `<form class="g-form">${field("Goal", "title", 'required maxlength="200"', "wide")}
    <label class="wide">Type<select name="kind">${KINDS.map(([k,t]) => `<option value="${k}"${k === v.kind ? " selected" : ""}>${t}</option>`).join("")}</select></label>
    ${field("Number", "target", 'placeholder="$, % or a count"')}${field("So far", "progress", 'placeholder="0"')}
    <div class="g-q wide"${v.kind === "build" ? "" : " hidden"}>${field("By Mar 31", "q1", 'placeholder="even"')}${field("By Jun 30", "q2", 'placeholder="even"')}${field("By Sep 30", "q3", 'placeholder="even"')}
      <p>Running totals. Leave all three blank for even quarters.</p></div>
    ${field("By", "due", 'type="date"')}${field("Year", "year", 'type="number" min="2000" max="2100" required')}
    <p class="wide">Leave the number out for a goal you just check off.</p>
    <p class="g-msg wide" role="alert"></p>
    <div class="g-btns wide"><button type="submit" class="g-btn">${g ? "Save" : "Add"}</button><button type="button" class="pj-q" data-cancel>Cancel</button>${g ? `<button type="button" class="pj-q g-del" data-remove="${g.id}">Remove</button>` : ""}</div></form>`;
}
function card(g, typed){
  const editing = open === g.id, limit = g.kind === "limit", blank = g.progress == null;
  let body = "";
  if(g.target == null) body = `<button class="g-chk" data-${g.reached ? "undo" : "done"}="${g.id}"><span class="g-box">${g.reached ? "✓" : ""}</span>${g.reached ? "Reached" : "Mark reached"}</button>`;
  else {
    const of = limit ? `so far, limit ${num(g.target, g.unit)}` : `of ${num(g.target, g.unit)}`;
    const side = limit ? (g.over ? "Over the limit" : blank ? "" : g.reached ? "Held" : "Holding") : g.reached ? "Reached" : blank ? "" : `${g.pct}%`;
    body = `<div class="g-n"><b>${blank ? "–" : num(g.progress, g.unit)}</b><span>${of}${blank ? ", nothing entered yet" : ""}</span><em>${side}</em></div>
      <div class="g-bar"><b style="width:${g.pct}%"></b></div>`;
  }
  if(g.checkpoints.length) body += `<ol class="g-cp">${g.checkpoints.map(c => `<li class="${c.state}"><span>${day(c.date)}</span><b>${shortNum(c.amount, g.unit)}</b><small>${STATES[c.state]}</small></li>`).join("")}</ol>`;
  if(g.due) body += `<p class="g-due${g.late ? " late" : ""}">${g.late ? "Was due" : "By"} ${day(g.due)}</p>`;
  return `<section class="pj-box g-card ${g.kind} ${g.reached ? "reached" : ""} ${g.over ? "over" : ""}">
    <div class="g-h"><h2>${esc(g.title)}</h2><button class="pj-q" data-open="${g.id}" aria-expanded="${editing}">${editing ? "Close" : "Update"}</button></div>${body}${editing ? formHtml(g, typed) : ""}</section>`;
}
function draw(keepTyped){
  const typed = keepTyped && form() ? Object.fromEntries(new FormData(form())) : null;
  $("gMsg").textContent = "";
  $("gTitle").textContent = `Company goals ${GOALS.year}`;
  $("gSum").textContent = GOALS.total ? `${GOALS.reached} of ${GOALS.total} reached` : "";
  $("gNew").hidden = open === "new";
  $("gYears").hidden = GOALS.years.length < 2;
  $("gYears").innerHTML = GOALS.years.map(y => `<a href="/goals?year=${y}"${y === GOALS.year ? ' class="on" aria-current="page"' : ""}>${y}</a>`).join("");
  $("gList").innerHTML = (open === "new" ? `<section class="pj-box g-card build"><div class="g-h"><h2>New goal</h2></div>${formHtml(null, typed)}</section>` : "")
    + (GOALS.items.map(g => card(g, typed)).join("") || (open === "new" ? "" : `<p class="g-none">No goals for ${GOALS.year} yet.</p>`));
}
async function save(path, body){       // true once it's saved; otherwise says why and leaves the form as it was
  try {
    const r = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({year:GOALS.year, ...body}), credentials:"same-origin"});
    const j = await r.json();
    if(!j.ok){ say(j.error || "That didn't save."); return false; }
    GOALS = j.list; return true;
  } catch(e){ say("That didn't save. Check your connection, or sign in again."); return false; }
}
$("gNew").addEventListener("click", () => { open = "new"; draw(); form().elements.title.focus(); });
$("gList").addEventListener("click", async e => {
  const b = e.target.closest("[data-open],[data-done],[data-undo],[data-cancel],[data-remove]"); if(!b) return;
  const d = b.dataset;
  if(d.open){ open = open === +d.open ? null : +d.open; draw(); }
  else if(d.cancel !== undefined){ open = null; draw(); }
  else if(d.done || d.undo){ if(await save(`/goals/${d.done || d.undo}/${d.done ? "done" : "undo"}`)) draw(true); }
  else { const g = GOALS.items.find(x => x.id === +d.remove);
    if(g && confirm(`Remove "${g.title}"? This can't be undone.`) && await save(`/goals/${g.id}/remove`)){ open = null; draw(); } }
});
$("gList").addEventListener("change", e => { if(e.target.name === "kind") form().querySelector(".g-q").hidden = e.target.value !== "build"; });
$("gList").addEventListener("submit", async e => { e.preventDefault(); const btn = e.target.querySelector("[type=submit]"); btn.disabled = true;
  if(await save(open === "new" ? "/goals/add" : `/goals/${open}/update`, Object.fromEntries(new FormData(e.target)))){ open = null; draw(); }
  else btn.disabled = false; });
draw();
})();
</script>
"""


CSS = """
        .g-tools { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
        .pj .pj-seg[hidden], .g-btn[hidden] { display: none; }
        .g-btn { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; padding: 0 16px; border: none; border-radius: 10px;
                 background: #A83CC4; color: #FFFFFF; font-family: inherit; font-size: 14px; font-weight: 500; cursor: pointer; }
        .g-list { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; align-items: start; }
        .pj .g-card { margin: 0; padding: 16px 20px 20px; }
        .g-card.build { grid-column: 1 / -1; }
        .g-h { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }
        .g-h h2 { margin: 6px 0 0; font-size: 16px; font-weight: 600; line-height: 1.4; color: #FFFFFF; overflow-wrap: anywhere; min-width: 0; }
        .g-h .pj-q { margin-right: -10px; flex-shrink: 0; color: #FF9FCC; }
        .g-n { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 8px; margin-top: 12px; }
        .g-n b { font-size: 30px; font-weight: 600; line-height: 1.15; color: #FFFFFF; }
        .g-n span { font-size: 14px; color: #CBC7F0; }
        .g-n em { margin-left: auto; font-style: normal; font-size: 14px; font-weight: 500; color: #CBC7F0; }
        .g-bar { height: 10px; margin-top: 10px; border-radius: 5px; background: #14113A; overflow: hidden; }
        .g-bar b { display: block; height: 100%; background: linear-gradient(90deg, #FF4F8B, #9B4DEB); }
        .reached .g-bar b, .limit .g-bar b { background: #2bd4a0; }
        .reached .g-n em, .limit .g-n em { color: #2bd4a0; }
        .over .g-bar b { background: #FF5C8A; }
        .limit.over .g-n em { color: #FF9FCC; }
        .g-cp { list-style: none; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin: 16px 0 0; padding: 0; }
        .g-cp li { padding: 10px 12px; border: 1px solid #352F78; border-radius: 10px; }
        .g-cp span, .g-cp small { display: block; font-size: 12px; color: #ABA6DD; }
        .g-cp b { display: block; font-size: 17px; font-weight: 600; color: #E6E3FF; }
        .g-cp .next { border-color: #B45CF0; }
        .g-cp .next small { color: #E0B0FF; }
        .g-cp .met small { color: #2bd4a0; }
        .g-cp .missed small { color: #FF9FCC; }
        .g-due { margin: 12px 0 0; font-size: 13px; color: #ABA6DD; }
        .g-chk { display: flex; align-items: center; gap: 10px; min-height: 44px; margin-top: 8px; padding: 0; border: none; background: none;
                 font-family: inherit; font-size: 14px; color: #CBC7F0; cursor: pointer; }
        .g-box { display: flex; align-items: center; justify-content: center; width: 30px; height: 30px; border-radius: 50%;
                 border: 1.5px solid #7A73C4; color: #14113A; font-weight: 700; }
        .reached .g-box { background: #2bd4a0; border-color: #2bd4a0; }
        .g-none { grid-column: 1 / -1; margin: 0; padding: 28px 0; font-size: 14px; color: #ABA6DD; }
        .g-msg { margin: 0 0 12px; font-size: 14px; color: #FF9FCC; }
        .g-msg:empty { display: none; }
        .pj .g-form { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; align-items: end; max-width: 640px;
                      margin-top: 16px; padding-top: 16px; border-top: 1px solid #352F78; }
        .g-form .wide { grid-column: 1 / -1; }
        .g-form label { font-size: 12px; color: #ABA6DD; min-width: 0; }
        .g-form p { margin: 0; font-size: 12.5px; color: #ABA6DD; }
        .g-form p.g-msg { font-size: 14px; color: #FF9FCC; }
        .g-form input, .g-form select { display: block; width: 100%; min-width: 0; min-height: 44px; margin-top: 4px; padding: 8px 10px; font-family: inherit;
            font-size: 14px; color: #F3F1FF; background: #14113A; border: 1px solid #4A4396; border-radius: 8px; color-scheme: dark; }
        .g-form input:focus, .g-form select:focus { outline: 2px solid #B45CF0; outline-offset: 1px; }
        .g-q { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
        .g-q[hidden] { display: none; }
        .g-q p { grid-column: 1 / -1; }
        .g-btns { display: flex; align-items: center; gap: 6px; }
        .g-btns .pj-q { min-height: 44px; }
        .g-btns .g-del { margin-left: auto; color: #FF9FCC; }
        @media (max-width: 1000px) { .g-list { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
        @media (max-width: 760px) {
            .g-list { grid-template-columns: minmax(0, 1fr); gap: 12px; }
            .pj .g-card { padding: 12px 16px 16px; }
            .g-cp { gap: 6px; }
            .g-cp li { padding: 8px; }
            .g-cp b { font-size: 14px; }
        }
"""
