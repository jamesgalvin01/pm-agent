"""
coastline.py — the Home page (/): Rowan's Coastline.

A night-time waterfront you can spin and tap, in place of the old Stacking plan:
  * every project is a glowing tower on the shore. Its height is its open work,
    split into colored bands: red = past due, amber = waiting on someone,
    violet = due in the next 7 days, slate = later. A red light pillar rises
    from any tower holding past-due work; the beacon on top is red / amber / green.
  * the lighthouse in the bay is today's Must Accomplish list: one ring per
    must, gold when done. Its beam turns gold when the day is topped out.
  * the company goals panel (goals.py) tracks the year's goals; the forms to add
    and update them are in the panel itself.
  * the cyan buoy is the Outlook inbox (unread count), the boats offshore are
    the lead pipeline (bigger boat = bigger contract, green sail = won).
Tapping anything opens a plain list with big Done / +3 days / ★ Today buttons,
so the 3D view is for seeing the shape of the work and the lists are for acting.

The data comes from sphere.gather() and sphere.inbox_status() (unchanged);
the route lives in dashboard.py so it gets the normal header and sign-in.
"""

import json


def render(data: dict, updated: str) -> str:
    blob = json.dumps(data, default=str).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", blob).replace("__UPDATED__", updated)


TEMPLATE = r"""
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
#cst{--bg:#0b0922;--panel:rgba(34,29,88,.72);--line:#352F78;--ink:#E6E3FF;--muted:#9993D0;--accent:#B45CF0;--late:#ff4d6d;--wait:#fbbf24;--soon:#b45cf0;--later:#7c83c9;--ok:#2bd4a0;--cyan:#67e8f9;--gold:#fbbf24;
  --mono:"IBM Plex Mono",ui-monospace,Menlo,monospace;color:var(--ink);font-size:14px}
#cst *{box-sizing:border-box}
#cst .top{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 22px;padding:10px 18px;border-bottom:1px solid var(--line)}
#cst .hello{font-size:17px;font-weight:600;letter-spacing:-.01em}
#cst .hello small{display:block;font-size:12px;font-weight:400;color:var(--muted);margin-top:1px}
#cst .stats{display:flex;flex-wrap:wrap;gap:6px;margin-left:auto}
#cst .stat{background:rgba(12,10,38,.7);border:1px solid var(--line);border-radius:999px;padding:5px 12px;font-size:12.5px;color:#CBC7F0;cursor:pointer;font-family:inherit}
#cst .stat b{font-variant-numeric:tabular-nums;color:var(--ink);margin-right:4px}
#cst .stat.late b{color:var(--late)} #cst .stat.wait b{color:var(--wait)} #cst .stat.cy b{color:var(--cyan)} #cst .stat.gold b{color:var(--gold)}
#cst .stat:hover{border-color:var(--accent)}
#cst .grid{display:grid;grid-template-columns:minmax(0,1fr) 350px;height:calc(100vh - 128px);min-height:560px}
#cst .stage{position:relative;overflow:hidden;border-right:1px solid var(--line);background:#0b0922}
#cst canvas{position:absolute;inset:0;width:100%;height:100%;display:block;touch-action:none;cursor:grab}
#cst canvas:active{cursor:grabbing}
#cst .labels{position:absolute;inset:0;pointer-events:none;overflow:hidden}
#cst .lab{position:absolute;left:0;top:0;transform:translate(-50%,-100%);pointer-events:auto;cursor:pointer;background:rgba(14,11,42,.82);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);border:1px solid rgba(255,255,255,.1);border-left:3px solid var(--c,#818cf8);border-radius:8px;padding:4px 9px 5px;white-space:nowrap;font-family:inherit;color:var(--ink);text-align:left;transition:opacity .2s,border-color .2s;line-height:1.2}
#cst .lab b{font-size:12.5px;font-weight:600}
#cst .lab .n{font-family:var(--mono);font-size:12px;margin-left:7px;color:#fff}
#cst .lab small{display:block;font-size:10.5px;color:var(--muted);margin-top:1px}
#cst .lab small .r{color:var(--late)} #cst .lab small .a{color:var(--wait)} #cst .lab small .g{color:var(--ok)}
#cst .lab:hover,#cst .lab.sel{border-color:rgba(255,255,255,.45);border-left-color:var(--c)}
#cst .lab.sel{box-shadow:0 0 0 2px rgba(255,255,255,.25),0 6px 24px rgba(0,0,0,.5)}
#cst .lab.off{opacity:0;pointer-events:none}
#cst .lab.lh{--c:var(--gold)} #cst .lab.lh b{color:var(--gold)}
#cst .lab.buoy{--c:var(--cyan)} #cst .lab.buoy b{color:var(--cyan)}
#cst .lab.fleet{--c:#4ade80}
#cst .tools{transition:opacity .25s;position:absolute;left:12px;top:10px;right:12px;display:flex;flex-wrap:wrap;gap:6px;align-items:center;z-index:4;pointer-events:none}
#cst .tools > *{pointer-events:auto}
#cst .search{position:relative}
#cst .search input{width:250px;background:rgba(12,10,38,.88);border:1px solid var(--line);border-radius:999px;color:var(--ink);padding:8px 14px;font:inherit;font-size:13px}
#cst .search input:focus{outline:2px solid var(--accent);outline-offset:1px}
#cst .results{position:absolute;top:40px;left:0;width:320px;max-width:calc(100vw - 40px);background:rgba(20,17,58,.97);border:1px solid var(--line);border-radius:12px;padding:4px;max-height:340px;overflow:auto;box-shadow:0 10px 30px rgba(0,0,0,.5)}
#cst .results[hidden]{display:none}
#cst .results button{display:block;width:100%;text-align:left;background:none;border:0;color:var(--ink);padding:8px 10px;border-radius:8px;font:inherit;font-size:12.5px;cursor:pointer}
#cst .results button:hover,#cst .results button.hi{background:rgba(155,77,235,.22)}
#cst .results button small{color:var(--muted);display:block;font-size:11px}
#cst .chip{background:rgba(12,10,38,.88);border:1px solid var(--line);color:#CBC7F0;border-radius:999px;padding:7px 13px;font:inherit;font-size:12px;cursor:pointer;white-space:nowrap;min-height:32px}
#cst .chip:hover{border-color:var(--accent);color:var(--ink)}
#cst .chip.on{color:#fff;border-color:transparent;background:linear-gradient(90deg,#FF4F8B,#9B4DEB)}
#cst .legend{position:absolute;left:12px;bottom:10px;right:12px;display:flex;flex-wrap:wrap;gap:4px 14px;font-size:11px;color:var(--muted);pointer-events:none;z-index:2}
#cst .legend i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px;vertical-align:-1px}
#cst .hint{position:absolute;left:50%;top:56px;transform:translateX(-50%);background:rgba(14,11,42,.85);border:1px solid var(--line);border-radius:999px;padding:6px 14px;font-size:12px;color:#CBC7F0;pointer-events:none;transition:opacity .6s;z-index:2;white-space:nowrap}
#cst .toast{position:absolute;left:50%;bottom:40px;transform:translateX(-50%);background:rgba(20,17,58,.97);border:1px solid var(--gold);color:var(--ink);padding:9px 16px;border-radius:999px;font-size:13px;z-index:8;max-width:calc(100% - 32px)}
#cst .toast[hidden]{display:none}
/* detail sheet: left card on desktop, bottom sheet on phones */
#cst .sheet{position:absolute;left:14px;top:60px;bottom:40px;z-index:6;width:min(390px,calc(100% - 28px));display:flex;flex-direction:column;background:rgba(18,15,52,.96);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border:1px solid var(--line);border-radius:16px;box-shadow:0 14px 50px rgba(0,0,0,.55);transform:translateX(0);transition:transform .28s ease,opacity .28s}
#cst .sheet[hidden]{display:flex;transform:translateX(-30px);opacity:0;pointer-events:none}
#cst .sheet .hd{padding:14px 16px 10px;border-bottom:1px solid var(--line);position:relative}
#cst .sheet .hd .k{font-family:var(--mono);font-size:10px;letter-spacing:.09em;text-transform:uppercase;color:var(--muted)}
#cst .sheet .hd h3{margin:3px 34px 8px 0;font-size:18px;font-weight:600;letter-spacing:-.01em;display:flex;align-items:center;gap:8px}
#cst .sheet .hd h3 i{width:12px;height:12px;border-radius:3px;flex:none}
#cst .sheet .x{position:absolute;right:10px;top:8px;background:rgba(155,77,235,.18);border:0;color:var(--ink);width:34px;height:34px;border-radius:50%;font-size:18px;cursor:pointer}
#cst .sbar{display:flex;height:8px;border-radius:4px;overflow:hidden;background:rgba(12,10,38,.8)}
#cst .sbar b{display:block;height:100%}
#cst .pills{display:flex;flex-wrap:wrap;gap:6px;margin-top:9px}
#cst .pill{font-size:11.5px;padding:3px 9px;border-radius:999px;background:rgba(12,10,38,.7);border:1px solid var(--line);color:#CBC7F0}
#cst .pill b{color:var(--ink);font-variant-numeric:tabular-nums}
#cst .sheet .bd{overflow-y:auto;padding:6px 10px 14px;flex:1;-webkit-overflow-scrolling:touch}
#cst .sec{font-family:var(--mono);font-size:10.5px;letter-spacing:.09em;text-transform:uppercase;margin:12px 6px 4px;display:flex;align-items:center;gap:7px}
#cst .sec i{width:8px;height:8px;border-radius:2px}
#cst .trow{display:grid;grid-template-columns:1fr auto;gap:8px;align-items:center;padding:8px 6px;border-top:1px solid rgba(53,47,120,.55);border-radius:8px;transition:background .3s}
#cst .trow:first-of-type{border-top:0}
#cst .trow.flash{background:rgba(251,191,36,.18)}
#cst .trow.gone{opacity:.35;pointer-events:none}
#cst .tdesc{font-size:13px;line-height:1.38}
#cst .tdesc small{display:block;color:var(--muted);font-size:11.5px;margin-top:2px}
#cst .tdesc small .r{color:var(--late)} #cst .tdesc small .a{color:var(--wait)}
#cst .tact{display:flex;gap:4px}
#cst .tact button,#cst .tact a{background:rgba(155,77,235,.16);border:0;color:var(--ink);border-radius:9px;min-width:36px;height:36px;padding:0 8px;font:inherit;font-size:12.5px;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;text-decoration:none}
#cst .tact button:hover,#cst .tact a:hover{background:rgba(155,77,235,.38)}
#cst .tact .ok{background:rgba(43,212,160,.16);color:var(--ok);font-weight:700}
#cst .tact .ok:hover{background:rgba(43,212,160,.32)}
#cst .tact .star.on{color:var(--gold)}
#cst .empty{padding:18px 8px;color:var(--muted);font-size:13px;text-align:center}
#cst .sheet .ft{padding:10px 14px;border-top:1px solid var(--line);display:flex;gap:8px;flex-wrap:wrap;align-items:center;font-size:12.5px}
#cst .sheet .ft a{color:#FF8FC4}
#cst .kv{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;font-size:13px;margin:10px 6px}
#cst .kv dt{color:var(--muted)} #cst .kv dd{margin:0}
#cst .mail{padding:8px 6px;border-top:1px solid rgba(53,47,120,.55);font-size:12.5px;line-height:1.35}
#cst .mail small{display:block;color:var(--muted);font-size:11px}
/* right rail */
#cst .rail{overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:12px}
#cst .panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:12px}
#cst .panel h2{margin:0 0 10px;font-family:var(--mono);font-size:10.5px;font-weight:500;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);display:flex;justify-content:space-between;gap:8px}
#cst .panel h2 span{color:var(--ink)}
#cst .panel.must{border-color:rgba(251,191,36,.5);box-shadow:0 0 0 1px rgba(251,191,36,.12),0 8px 30px rgba(251,191,36,.07)}
#cst .panel.must h2{color:var(--gold)}
#cst .mprog{height:6px;background:rgba(12,10,38,.8);border-radius:3px;overflow:hidden;margin:-2px 0 8px}
#cst .mprog b{display:block;height:100%;width:0;background:linear-gradient(90deg,#fbbf24,#f8fafc);transition:width .4s}
#cst .mrow{display:grid;grid-template-columns:28px 1fr auto auto;gap:6px;align-items:center;padding:3px 0;border-top:1px solid rgba(53,47,120,.6)}
#cst .mrow:first-child{border-top:0}
#cst .mchk{width:26px;height:26px;border-radius:7px;border:1.5px solid #f8fafc;background:none;color:#14113A;font-weight:700;cursor:pointer;font-size:13px;line-height:1}
#cst .mrow.done .mchk{background:var(--gold);border-color:var(--gold)}
#cst .mtxt{background:none;border:0;color:var(--ink);text-align:left;font:inherit;font-size:12.5px;line-height:1.35;cursor:pointer;padding:4px 2px;border-radius:6px}
#cst .mtxt:hover{background:rgba(155,77,235,.16)}
#cst .mtxt small{display:block;color:var(--muted);font-size:11px}
#cst .mrow.done .mtxt span{color:var(--muted);text-decoration:line-through}
#cst .mact{background:none;border:0;color:var(--muted);cursor:pointer;font-size:14px;padding:6px 7px;border-radius:6px;min-width:32px;min-height:32px}
#cst .mact:hover{color:var(--ink);background:rgba(155,77,235,.2)}
#cst .madd{display:flex;gap:6px;margin-top:8px}
#cst .madd input{flex:1;min-width:0;background:rgba(12,10,38,.7);border:1px solid var(--line);border-radius:999px;color:var(--ink);padding:8px 12px;font:inherit;font-size:12.5px}
#cst .madd input:focus{outline:2px solid var(--gold);outline-offset:1px}
#cst .prow{display:grid;grid-template-columns:10px minmax(0,1fr) 92px 28px;gap:8px;align-items:center;width:100%;padding:6px 4px;background:none;border:0;border-radius:8px;color:inherit;font:inherit;font-size:12.5px;text-align:left;cursor:pointer}
#cst .prow:hover,#cst .prow.sel{background:rgba(155,77,235,.18)}
#cst .prow i{width:10px;height:10px;border-radius:3px}
#cst .prow span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#cst .prow .n{font-family:var(--mono);text-align:right}
#cst .lrow{display:grid;grid-template-columns:1fr auto;gap:8px;padding:6px 4px;font-size:12.5px;border-top:1px solid rgba(53,47,120,.5);background:none;border-left:0;border-right:0;border-bottom:0;width:100%;text-align:left;color:inherit;font-family:inherit;cursor:pointer;border-radius:6px}
#cst .lrow:first-child{border-top:0}
#cst .lrow:hover{background:rgba(155,77,235,.16)}
#cst .lrow small{color:var(--muted)}
#cst .lrow .v{font-family:var(--mono)}
#cst .goal{padding:8px 0;border-top:1px solid rgba(53,47,120,.6)}
#cst .goal:first-child{border-top:0;padding-top:0}
#cst .gtop{display:flex;align-items:flex-start;gap:8px}
#cst .gchk{flex:none;width:26px;height:26px;margin-top:3px;border-radius:7px;border:1.5px solid #f8fafc;background:none;color:#14113A;font-weight:700;cursor:pointer;font-size:13px;line-height:1}
#cst .goal.reached .gchk{background:var(--ok);border-color:var(--ok)}
#cst .gmain{flex:1;min-width:0;min-height:32px;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:0 10px;background:none;border:0;color:var(--ink);text-align:left;font:inherit;font-size:13px;line-height:1.35;cursor:pointer;padding:4px 2px;border-radius:6px}
#cst .gmain:hover{background:rgba(155,77,235,.16)}
#cst .gmain span{overflow-wrap:anywhere}
#cst .gmain .gpct{font-family:var(--mono);font-size:12px}
#cst .gmain small{grid-column:1/-1;color:var(--muted);font-size:11.5px;margin-top:1px}
#cst .goal.reached .gpct,#cst .gmain small .g{color:var(--ok)} #cst .gmain .r{color:var(--late)}
#cst .gbar{position:relative;height:6px;margin:5px 2px 0;background:rgba(12,10,38,.8);border-radius:3px;overflow:hidden}
#cst .gbar b{display:block;height:100%;background:linear-gradient(90deg,#FF4F8B,#9B4DEB)}
#cst .gbar i{position:absolute;top:0;bottom:0;width:2px;background:#9993D0}
#cst .goal.reached .gbar b,#cst .goal.limit .gbar b{background:var(--ok)}
#cst .goal.over .gbar b{background:var(--late)}
#cst .gform{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;align-items:end;padding:10px 2px 4px}
#cst .gform label{font-size:11.5px;color:var(--muted)}
#cst .gform .wide{grid-column:1/-1}
#cst .gform input,#cst .gform select{display:block;width:100%;min-width:0;min-height:38px;margin-top:3px;background:rgba(12,10,38,.7);border:1px solid var(--line);border-radius:9px;color:var(--ink);padding:7px 10px;font:inherit;font-size:13px;color-scheme:dark}
#cst .gform input:focus,#cst .gform select:focus{outline:2px solid var(--accent);outline-offset:1px}
#cst .gform .gq{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
#cst .gform .gq[hidden]{display:none}
#cst .gform .gq .note{grid-column:1/-1}
#cst .gform .gbtns{display:flex;gap:6px;align-items:center}
#cst .gform .gdel{margin-left:auto;color:#FF9FCC}
#cst .gmsg{margin:6px 0 0;font-size:12px;color:#FF9FCC}
#cst .gmsg:empty{display:none}
#cst .gyears{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px}
#cst .gyears[hidden]{display:none}
#cst #goalNew{margin-top:8px}
#cst .note{font-size:11.5px;color:var(--muted);line-height:1.5;margin:0}
#cst button:focus-visible,#cst a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
@media (max-width:900px){
  #cst .grid{grid-template-columns:1fr;height:auto}
  #cst .stage{height:68vh;min-height:460px;border-right:0;border-bottom:1px solid var(--line)}
  #cst .stats{margin-left:0;width:100%}
  #cst .search{flex:1 1 100%} #cst .search input{width:100%}
  #cst .sheet{left:0;right:0;top:auto;bottom:0;width:100%;border-radius:18px 18px 0 0;border-bottom:0}
  #cst .sheet[hidden]{transform:translateY(40px)}
  #cst .legend{font-size:10px;gap:3px 10px}
  #cst .lab small{display:none}
  #cst .rail{overflow:visible}
  #cst .hint{top:auto;bottom:34px;font-size:11px}
  #cst .stage{height:76vh}
  #cst .stage.sheeton .tools,#cst .stage.sheeton .legend{opacity:0;pointer-events:none}
  #cst .sheet{max-height:56%}
}
</style>
<div id="cst">
  <div class="top">
    <div class="hello" id="hello">Good evening<small id="helloSub"></small></div>
    <div class="stats">
      <button class="stat" data-list="open"><b id="sOpen">0</b>open</button>
      <button class="stat late" data-list="late"><b id="sLate">0</b>past due</button>
      <button class="stat wait" data-list="wait"><b id="sWait">0</b>waiting</button>
      <button class="stat gold" data-open="today"><b id="sToday">–</b>today</button>
      <button class="stat cy" data-open="inbox"><b id="sUnread">–</b>unread</button>
      <button class="stat" id="goalStat"><b>–</b>goals</button>
    </div>
  </div>
  <div class="grid">
    <section class="stage" id="stage" aria-label="3D coastline of projects, today's list, inbox and leads">
      <canvas id="gl"></canvas>
      <div class="labels" id="labels"></div>
      <div class="tools">
        <div class="search"><input id="q" type="search" placeholder="Find a task, project or lead…" autocomplete="off" aria-label="Search"><div class="results" id="results" hidden role="listbox"></div></div>
        <button class="chip" id="resetBtn">⟲ Reset view</button>
        <button class="chip" id="spinBtn" aria-pressed="true">Pause</button>
      </div>
      <div class="hint" id="hint">Tap a tower, the lighthouse, the buoy or a boat · drag to turn · pinch to zoom</div>
      <div class="toast" id="toast" hidden role="status"></div>
      <div class="legend">
        <span><i style="background:var(--late)"></i>Past due</span><span><i style="background:var(--wait)"></i>Waiting on others</span>
        <span><i style="background:var(--soon)"></i>Due in 7 days</span><span><i style="background:var(--later)"></i>Later</span>
        <span>🗼 Today · 🛟 Inbox · ⛵ Leads</span>
      </div>
      <div class="sheet" id="sheet" hidden role="dialog" aria-live="polite">
        <div class="hd"><button class="x" id="sheetX" aria-label="Close">×</button><div id="sheetHd"></div></div>
        <div class="bd" id="sheetBd"></div>
        <div class="ft" id="sheetFt"></div>
      </div>
    </section>
    <div class="rail">
      <div class="panel must" id="mustPanel">
        <h2>Must accomplish today <span id="mustHead"></span></h2>
        <div class="mprog"><b id="mustBar"></b></div>
        <div id="mustList"></div>
        <form id="mustAdd" class="madd"><input id="mustInput" placeholder="Add a must, or a task # (e.g. 3772)" aria-label="Add a must" autocomplete="off"><button type="submit" class="chip on">Add</button></form>
        <p class="note" style="margin:6px 0 0">Resets 6 AM with your top register items; unfinished ones roll over. ★ any task to add it. Telegram: /musts, /must.</p>
      </div>
      <div class="panel" id="goalPanel">
        <h2><div id="goalTitle">Company goals</div><span id="goalHead"></span></h2>
        <div class="gyears" id="goalYears" hidden></div>
        <div id="goalList"></div>
        <p class="gmsg" id="goalMsg" role="alert"></p>
        <button class="chip" id="goalNew">Add a goal</button>
      </div>
      <div class="panel"><h2>Projects <span>tap to fly there</span></h2><div id="projList"></div></div>
      <div class="panel"><h2>Lead pipeline <span id="pipeTotal"></span></h2><div id="leadList"></div></div>
      <p class="note"><b style="color:var(--ink)">How to read it:</b> each tower is a project; taller = more open work. Bands run red (past due) at the base, then amber (waiting on someone), violet (due within 7 days) and slate (later). A red light pillar means something is past due. The lighthouse rings are today's musts and turn gold as you finish them. Live · updated __UPDATED__ · refreshes every 10 minutes.</p>
    </div>
  </div>
</div>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/postprocessing/EffectComposer.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/postprocessing/RenderPass.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/postprocessing/ShaderPass.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/shaders/CopyShader.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/shaders/LuminosityHighPassShader.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/postprocessing/UnrealBloomPass.js"></script>
<script>
(function(){
const DATA = __DATA__;
const TODAY = DATA.today;
const $ = id => document.getElementById(id);
const esc = s => String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const short = (s,n) => s.length>n ? s.slice(0,n-1)+"…" : s;
const dayDiff = d => d ? Math.round((Date.parse(TODAY) - Date.parse(d)) / 86400000) : null;
const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const fmtDate = d => { if(!d) return ""; const [y,m,dd] = d.split("-"); return MON[+m-1]+" "+(+dd); };
const fmt$ = v => "$" + (v>=1e6 ? (v/1e6).toFixed(1)+"M" : Math.round(v/1000)+"K");
const addDays = (d,n) => { const x = new Date(Date.parse(d)+n*86400000); return x.toISOString().slice(0,10); };
const REDUCED = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
const STALE_DAYS = 5;
const C = {late:"#ff4d6d", wait:"#fbbf24", soon:"#b45cf0", later:"#7c83c9", ok:"#2bd4a0", gold:"#fbbf24", cyan:"#67e8f9"};
const BANDS = [["late","Past due"],["wait","Waiting on others"],["soon","Due in the next 7 days"],["later","Later"]];

// ---------- data ----------
const PALETTE = ["#818cf8","#38bdf8","#c084fc","#f472b6","#4ade80","#e2e8f0","#2dd4bf","#fda4af","#a3e635","#fcd34d","#93c5fd","#f0abfc"];
const SHORT = {"Miami Coastline":"MCM General","Farbstein Residence":"Farbstein"};
const PROJ = {};
DATA.projects.forEach(([id,name],i) => PROJ[id] = {id, name, short:SHORT[name]||name, color:PALETTE[i%PALETTE.length]});
PROJ[0] = {id:0, name:"No project assigned", short:"Unassigned", color:"#64748b"};
const doneBy = {}; DATA.done.forEach(d => { const p = PROJ[d[0]] ? d[0] : 0; doneBy[p] = (doneBy[p]||0) + (+d[3]); });

let tasks = DATA.open.map(r => ({id:r[0], p:PROJ[r[1]]?r[1]:0, desc:r[2]||"", due:r[3], pri:r[4]||"medium", bic:r[5], wait:r[6], block:r[7], touched:r[9], upd:r[10]}));
function classify(t){
  t.late = dayDiff(t.due); t.idle = dayDiff(t.touched);
  t.waiting = t.bic === "waiting"; t.stale = t.waiting && t.idle !== null && t.idle >= STALE_DAYS;
  t.band = (t.late !== null && t.late > 0) ? "late" : t.waiting ? "wait" : (t.due && t.late >= -7) ? "soon" : "later";
}
tasks.forEach(classify);
let MUSTS = DATA.musts || null;
const INBOX = DATA.inbox || null;
const mailTot = {}; DATA.mail.forEach(([s,c]) => mailTot[s] = (mailTot[s]||0) + (+c));
const draftsPending = (mailTot.pending||0) + (mailTot.draft||0) + (mailTot.proposed||0);
const LEADS = DATA.leads.map(([name,val,status],i) => ({i, name, val:+val||0, status}));
const onToday = id => MUSTS && MUSTS.items.some(m => m.task_id === id && m.status !== "done");
const bandSort = {late:0, wait:1, soon:2, later:3};
const sortTasks = list => list.slice().sort((a,b) => bandSort[a.band]-bandSort[b.band] || (b.late??-999)-(a.late??-999) || (a.due||"9").localeCompare(b.due||"9"));

function counts(p){
  const c = {late:0, wait:0, soon:0, later:0, open:0, stale:0};
  tasks.forEach(t => { if(t.p === p){ c[t.band]++; c.open++; if(t.stale) c.stale++; } });
  return c;
}
// which projects get a tower: anything with open work, plus named projects with history
let order = Object.values(PROJ).filter(P => P.id !== 0 || tasks.some(t => t.p === 0)).map(P => P.id);
order = order.filter(id => counts(id).open > 0 || doneBy[id] || id !== 0);
order.sort((a,b) => counts(b).open - counts(a).open || a - b);
// biggest in the middle of the shore, alternating outward
const arranged = []; order.forEach((id,i) => i % 2 ? arranged.push(id) : arranged.unshift(id));

// ---------- three.js setup ----------
const stage = $("stage"), canvas = $("gl");
const renderer = new THREE.WebGLRenderer({canvas, antialias:true, alpha:false});
renderer.setPixelRatio(Math.min(window.devicePixelRatio||1, 2));
const scene = new THREE.Scene();
scene.background = new THREE.Color("#0b0922");
const camera = new THREE.PerspectiveCamera(42, 1, .1, 600);
const V = (x,y,z) => new THREE.Vector3(x,y,z);

scene.add(new THREE.HemisphereLight(0x8f7cff, 0x0b0922, .55));
scene.add(new THREE.AmbientLight(0x3a3170, .5));
const moon = new THREE.DirectionalLight(0xc9c2ff, .55); moon.position.set(-20, 30, 18); scene.add(moon);
const lhLight = new THREE.PointLight(0xffe8b0, .9, 22, 2); lhLight.position.set(0, 7, 0); scene.add(lhLight);

// sky dome with a violet horizon glow
scene.add(new THREE.Mesh(new THREE.SphereGeometry(300, 32, 16), new THREE.ShaderMaterial({side:THREE.BackSide, depthWrite:false,
  vertexShader:"varying vec3 vD; void main(){ vD = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }",
  fragmentShader:`varying vec3 vD; void main(){ float h = vD.y;
    vec3 top = vec3(.028,.024,.09), hor = vec3(.20,.10,.36), pink = vec3(.42,.12,.34);
    vec3 c = mix(hor, top, smoothstep(0.,.45,h));
    c = mix(c, pink, (1.-smoothstep(0.,.12,abs(h)))*.35*smoothstep(-.6,.9,vD.z));
    if(h<0.) c = mix(hor*.6, vec3(.02,.02,.07), smoothstep(0.,-.2,h));
    gl_FragColor = vec4(c,1.); }`})));
// stars
(function(){ const n = 900, pos = new Float32Array(n*3); let s = 11;
  const r = () => (s = (s*16807) % 2147483647, (s-1)/2147483646);
  for(let i=0;i<n;i++){ const th = r()*Math.PI*2, ph = Math.acos(1 - r()*.95), R = 250;
    pos.set([R*Math.sin(ph)*Math.cos(th), R*Math.cos(ph)+8, R*Math.sin(ph)*Math.sin(th)], i*3); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(pos,3));
  scene.add(new THREE.Points(g, new THREE.PointsMaterial({color:0xd8d4ff, size:1.1, sizeAttenuation:false, transparent:true, opacity:.75, depthWrite:false})));
})();

// water
const waterMat = new THREE.ShaderMaterial({transparent:true, uniforms:{uTime:{value:0}},
  vertexShader:"varying vec3 vW; void main(){ vec4 w = modelMatrix*vec4(position,1.); vW = w.xyz; gl_Position = projectionMatrix*viewMatrix*w; }",
  fragmentShader:`uniform float uTime; varying vec3 vW;
    void main(){ float d = length(vW.xz);
      float wob = sin(vW.x*.35 + uTime*.35)*1.4 + sin(vW.x*.13 - uTime*.2)*2.;
      float l = smoothstep(.93, 1., sin((vW.z + wob)*1.7 - uTime*.9));
      float l2 = smoothstep(.97, 1., sin((vW.x*.7 + vW.z*.5 + wob*.5)*2.3 + uTime*.6));
      vec3 base = mix(vec3(.055,.045,.17), vec3(.03,.025,.10), smoothstep(8., 60., d));
      vec3 c = base + vec3(.35,.42,1.)*(l*.10 + l2*.05)*(1. - smoothstep(12., 70., d));
      c = mix(c, vec3(.043,.035,.13), smoothstep(70., 200., d));
      gl_FragColor = vec4(c, mix(.78, 1., smoothstep(6., 45., d))); }`});
const water = new THREE.Mesh(new THREE.PlaneGeometry(600, 600, 1, 1).rotateX(-Math.PI/2), waterMat);
water.renderOrder = 1; scene.add(water);

// ---------- the shore: a crescent of land around the bay ----------
const N = arranged.length;
const SPREAD = Math.min(118, Math.max(40, N*14)) * Math.PI/180;   // half-angle of the shore
const R_IN = 10.5, R_OUT = 17, R_T = 13.6;
const posAt = (a, r) => V(r*Math.sin(a), 0, -r*Math.cos(a));
const LAND_Y = .6;
(function(){
  const pad = .16, a0 = -SPREAD - pad, a1 = SPREAD + pad, steps = 64, sh = new THREE.Shape(), w = (R_OUT-R_IN)/2, Rm = (R_OUT+R_IN)/2;
  const P = (a,r) => [r*Math.sin(a), r*Math.cos(a)];
  sh.moveTo(...P(a0, R_OUT));
  for(let i=1;i<=steps;i++) sh.lineTo(...P(a0+(a1-a0)*i/steps, R_OUT));
  const cap = (a, from) => { const [cx,cy] = P(a, Rm); for(let i=1;i<=12;i++){ const t = from + Math.PI*i/12; const ux = Math.sin(a), uy = Math.cos(a), vx = Math.cos(a), vy = -Math.sin(a);
      sh.lineTo(cx + w*(ux*Math.cos(t) + vx*Math.sin(t)), cy + w*(uy*Math.cos(t) + vy*Math.sin(t))); } };
  cap(a1, 0);
  for(let i=steps-1;i>=0;i--) sh.lineTo(...P(a0+(a1-a0)*i/steps, R_IN));
  cap(a0, Math.PI);
  const geo = new THREE.ExtrudeGeometry(sh, {depth:.6, bevelEnabled:true, bevelThickness:.12, bevelSize:.35, bevelSegments:2, curveSegments:4});
  geo.rotateX(-Math.PI/2);
  const land = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({color:"#1c1846", roughness:.85, metalness:.05, emissive:"#120f33", emissiveIntensity:.6}));
  land.position.y = -.12; scene.add(land);
  // glowing shoreline on both edges
  [R_IN-.36, R_OUT+.36].forEach((r,k) => { const pts = [];
    for(let i=0;i<=steps;i++) pts.push(posAt(a0+(a1-a0)*i/steps, r).setY(.03));
    scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({color:k?"#6d5bd0":"#67e8f9", transparent:true, opacity:k?.35:.6}))); });
  // promenade path along the towers
  const pts = []; for(let i=0;i<=steps;i++) pts.push(posAt(a0+.1+(a1-a0-.2)*i/steps, R_T+1.9).setY(LAND_Y+.02));
  const path = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineDashedMaterial({color:"#8a7fe0", dashSize:.25, gapSize:.25, transparent:true, opacity:.45}));
  path.computeLineDistances(); scene.add(path);
})();

// ---------- towers ----------
const TW = 1.75, PODIUM = .28, CROWN = .32, SPIRE = .9;
const maxOpen = Math.max(1, ...arranged.map(id => counts(id).open));
const UNIT = Math.min(.62, 11 / maxOpen);          // height per open task
const pickables = [];
const towers = {};
const glow = c => new THREE.MeshStandardMaterial({color:c, emissive:c, emissiveIntensity:.2, roughness:.38, metalness:.1});
function disposeGroup(g){ g.traverse(o => { if(o.geometry) o.geometry.dispose(); if(o.material) o.material.dispose(); }); while(g.children.length) g.remove(g.children[0]); }
function mirrorOf(src, dst){ disposeGroup(dst); src.children.forEach(o => { if(o.userData.noMirror) return; const m = o.clone(); if(m.material){ m.material = m.material.clone(); m.material.transparent = true; m.material.opacity = (m.material.opacity??1) * .2; m.material.depthWrite = false; m.material.side = THREE.DoubleSide; } m.raycast = () => {}; dst.add(m); }); }

function buildTower(id){
  const T = towers[id], P = PROJ[id], c = counts(id), g = T.grp;
  pickables.splice(0, pickables.length, ...pickables.filter(o => o.userData.tower !== id));
  disposeGroup(g);
  const pc = new THREE.Color(P.color);
  const pod = new THREE.Mesh(new THREE.BoxGeometry(2.6, PODIUM, 2.6), new THREE.MeshStandardMaterial({color:pc.clone().multiplyScalar(.35), emissive:pc, emissiveIntensity:.18, roughness:.6}));
  pod.position.y = PODIUM/2; g.add(pod);
  let y = PODIUM; const lines = [];
  BANDS.forEach(([b]) => { const n = c[b]; if(!n) return; const h = n*UNIT;
    const m = new THREE.Mesh(new THREE.BoxGeometry(TW, h - .03, TW), glow(C[b])); m.position.y = y + h/2; g.add(m);
    for(let i=0;i<n;i++){ const yy = y + i*UNIT + .001, s = TW/2 + .012;
      if(i) lines.push(-s,yy,-s, s,yy,-s,  s,yy,-s, s,yy,s,  s,yy,s, -s,yy,s,  -s,yy,s, -s,yy,-s); }
    y += h; });
  if(lines.length){ const lg = new THREE.BufferGeometry(); lg.setAttribute("position", new THREE.BufferAttribute(new Float32Array(lines),3));
    g.add(new THREE.LineSegments(lg, new THREE.LineBasicMaterial({color:"#0b0922", transparent:true, opacity:.55}))); }
  const body = y - PODIUM;
  if(body > 0){ const eg = new THREE.EdgesGeometry(new THREE.BoxGeometry(TW+.02, body, TW+.02)); const e = new THREE.LineSegments(eg, new THREE.LineBasicMaterial({color:"#ffffff", transparent:true, opacity:.28})); e.position.y = PODIUM + body/2; g.add(e); }
  const crown = new THREE.Mesh(new THREE.BoxGeometry(TW*.78, CROWN, TW*.78), new THREE.MeshStandardMaterial({color:pc, emissive:pc, emissiveIntensity:.75, roughness:.3}));
  crown.position.y = y + CROWN/2; g.add(crown); y += CROWN;
  const spire = new THREE.Mesh(new THREE.CylinderGeometry(.035, .05, SPIRE, 6), new THREE.MeshBasicMaterial({color:"#cfc8ff"})); spire.position.y = y + SPIRE/2; g.add(spire); y += SPIRE;
  const health = c.late ? C.late : c.stale ? C.wait : C.ok;
  const beacon = new THREE.Mesh(new THREE.SphereGeometry(.17, 16, 12), new THREE.MeshBasicMaterial({color:health})); beacon.position.y = y; beacon.userData.noMirror = true; g.add(beacon);
  T.beacon = beacon; T.top = y + .25; T.c = c;
  if(c.late){ // red light pillar: something here is past due
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(.18, .55, 9, 16, 1, true), new THREE.ShaderMaterial({transparent:true, depthWrite:false, blending:THREE.AdditiveBlending, side:THREE.DoubleSide, uniforms:{uTime:{value:0}, uC:{value:new THREE.Color(C.late)}},
      vertexShader:"varying float vY; void main(){ vY = position.y/9.+.5; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }",
      fragmentShader:"uniform float uTime; uniform vec3 uC; varying float vY; void main(){ float a = (1.-vY)*(1.-vY)*(.28+.12*sin(uTime*2.4)); gl_FragColor = vec4(uC*a, a); }"}));
    beam.position.y = y + 4.5; beam.userData.noMirror = true; beam.renderOrder = 3; g.add(beam); T.beam = beam;
  } else T.beam = null;
  const hit = new THREE.Mesh(new THREE.BoxGeometry(3.2, y + 1.5, 3.2), new THREE.MeshBasicMaterial({transparent:true, opacity:0, depthWrite:false, colorWrite:false}));
  hit.position.y = (y+1.5)/2; hit.userData = {tower:id, pick:{type:"project", id}, noMirror:true}; g.add(hit); pickables.push(hit);
  mirrorOf(g, T.mirror);
  updateLabel(id);
}
function makeLabel(cls, onClick){ const el = document.createElement("button"); el.className = "lab " + cls; el.addEventListener("click", e => { e.stopPropagation(); onClick(); }); $("labels").appendChild(el); return el; }
function updateLabel(id){ const T = towers[id], P = PROJ[id], c = T.c;
  const bits = []; if(c.late) bits.push(`<span class="r">${c.late} past due</span>`); if(c.wait) bits.push(`<span class="a">${c.wait} waiting</span>`);
  if(!bits.length) bits.push(c.open ? `${c.soon} due this week` : `<span class="g">all clear</span>`);
  T.label.innerHTML = `<b>${esc(P.short)}</b><span class="n">${c.open}</span><small>${bits.join(" · ")}</small>`;
  T.label.style.setProperty("--c", P.color); T.label.setAttribute("aria-label", `${P.name}: ${c.open} open`);
  T.label.lw = 0; }
arranged.forEach((id,i) => {
  const a = N === 1 ? 0 : -SPREAD + 2*SPREAD*i/(N-1), p = posAt(a, R_T);
  const grp = new THREE.Group(), mirror = new THREE.Group();
  grp.position.set(p.x, LAND_Y, p.z); grp.rotation.y = -a; grp.scale.y = .001;
  mirror.position.set(p.x, -LAND_Y, p.z); mirror.rotation.y = -a; mirror.scale.y = -.001; mirror.renderOrder = -1;
  scene.add(grp); scene.add(mirror);
  towers[id] = {id, a, pos:p, grp, mirror, grow:0, growTo:1, delay:i*.07 + .2, label:makeLabel("", () => openProject(id))};
  buildTower(id);
});

// ---------- lighthouse: today's must list ----------
const LH = {grp:new THREE.Group(), mirror:new THREE.Group(), ringH:.52, rings:[], beamPivot:new THREE.Group()};
scene.add(LH.grp); scene.add(LH.mirror); LH.mirror.scale.y = -1; LH.mirror.position.y = -.5;
(function(){ const isl = new THREE.Mesh(new THREE.CylinderGeometry(2.3, 2.7, .62, 40), new THREE.MeshStandardMaterial({color:"#1c1846", roughness:.9, emissive:"#120f33", emissiveIntensity:.6})); isl.position.y = .19; scene.add(isl);
  const ring = []; for(let i=0;i<=64;i++){ const t = i/64*Math.PI*2; ring.push(V(Math.cos(t)*2.75, .03, Math.sin(t)*2.75)); }
  scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(ring), new THREE.LineBasicMaterial({color:"#fbbf24", transparent:true, opacity:.55})));
  LH.grp.position.y = .5; })();
const beamMat = new THREE.ShaderMaterial({transparent:true, depthWrite:false, blending:THREE.AdditiveBlending, side:THREE.DoubleSide, uniforms:{uC:{value:new THREE.Color("#fff3d1")}, uA:{value:.22}},
  vertexShader:"varying float vL; void main(){ vL = position.y/22.+.5; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }",
  fragmentShader:"uniform vec3 uC; uniform float uA; varying float vL; void main(){ float a = pow(vL,1.6)*uA; gl_FragColor = vec4(uC*a, a); }"});
function mustColor(m){ return m.status === "done" ? C.gold : m.flagged ? C.late : "#eae6ff"; }
function buildLighthouse(){
  disposeGroup(LH.grp); LH.grp.add(LH.beamPivot); disposeGroup(LH.beamPivot); LH.rings = [];
  pickables.splice(0, pickables.length, ...pickables.filter(o => !o.userData.lh));
  const items = MUSTS ? MUSTS.items : [], slots = Math.max(MUSTS ? MUSTS.max : 10, items.length), H = LH.ringH;
  const rAt = j => 1.0 - .34*j/slots;
  for(let j=0;j<slots;j++){ const m = items[j], r0 = rAt(j), r1 = rAt(j+1);
    const mat = m ? (m.status === "done" ? new THREE.MeshStandardMaterial({color:C.gold, emissive:C.gold, emissiveIntensity:.6, roughness:.3})
                                          : new THREE.MeshStandardMaterial({color:mustColor(m), emissive:mustColor(m), emissiveIntensity:m.flagged?.5:.08, roughness:.5}))
                  : new THREE.MeshStandardMaterial({color:"#2a2560", roughness:.8, transparent:true, opacity:.75});
    const ring = new THREE.Mesh(new THREE.CylinderGeometry(r1, r0, H - .07, 28), mat); ring.position.y = j*H + H/2; ring.userData.must = m || null; LH.grp.add(ring); LH.rings.push(ring);
    const band = new THREE.Mesh(new THREE.CylinderGeometry(r1+.015, r1+.015, .06, 28), new THREE.MeshStandardMaterial({color:"#141034", roughness:.9})); band.position.y = (j+1)*H - .03; LH.grp.add(band); }
  const topY = slots*H, rt = rAt(slots);
  const deck = new THREE.Mesh(new THREE.CylinderGeometry(rt+.25, rt+.25, .1, 28), new THREE.MeshStandardMaterial({color:"#2b2566"})); deck.position.y = topY + .05; LH.grp.add(deck);
  const topped = MUSTS && MUSTS.topped_out;
  const lantern = new THREE.Mesh(new THREE.CylinderGeometry(rt*.8, rt*.8, .7, 20), new THREE.MeshStandardMaterial({color:topped?C.gold:"#fff3d1", emissive:topped?C.gold:"#fff3d1", emissiveIntensity:1.4, transparent:true, opacity:.9}));
  lantern.position.y = topY + .45; lantern.userData.noMirror = true; LH.grp.add(lantern);
  const cap = new THREE.Mesh(new THREE.ConeGeometry(rt*.95, .55, 20), new THREE.MeshStandardMaterial({color:"#3a3285", roughness:.5})); cap.position.y = topY + 1.07; LH.grp.add(cap);
  LH.beamPivot.position.y = topY + .45;
  beamMat.uniforms.uC.value.set(topped ? C.gold : "#fff3d1"); beamMat.uniforms.uA.value = topped ? .38 : .2;
  [0, Math.PI].forEach(r => { const b = new THREE.Mesh(new THREE.ConeGeometry(2.6, 22, 24, 1, true), beamMat); b.rotation.z = Math.PI/2; b.position.x = 11; b.renderOrder = 3; const holder = new THREE.Group(); holder.rotation.y = r; holder.add(b); LH.beamPivot.add(holder); });
  LH.beamPivot.userData.noMirror = true;
  lhLight.position.y = topY + 1; lhLight.color.set(topped ? C.gold : "#ffe8b0");
  const hit = new THREE.Mesh(new THREE.CylinderGeometry(1.9, 1.9, topY + 2, 12), new THREE.MeshBasicMaterial({transparent:true, opacity:0, depthWrite:false, colorWrite:false}));
  hit.position.y = (topY+2)/2; hit.userData = {lh:true, pick:{type:"today"}, noMirror:true}; LH.grp.add(hit); pickables.push(hit);
  LH.top = topY + 1.5;
  mirrorOf(LH.grp, LH.mirror);
  if(!LH.label) LH.label = makeLabel("lh", () => openToday());
  const done = MUSTS ? MUSTS.done : 0, tot = MUSTS ? MUSTS.total : 0;
  LH.label.innerHTML = `<b>Today</b><span class="n">${done}/${tot}</span><small>${topped ? "topped out ✓" : tot ? `${tot-done} to go` : "nothing yet"}</small>`;
  LH.label.lw = 0;
  $("sToday").textContent = tot ? `${done}/${tot}` : "–";
}

// ---------- inbox buoy ----------
const BUOY = {pos:posAt(-2.35, 6.6), grp:new THREE.Group(), ripples:[]};
(function(){ const g = BUOY.grp, unread = INBOX && INBOX.unread;
  g.position.copy(BUOY.pos); scene.add(g);
  const body = new THREE.Mesh(new THREE.CylinderGeometry(.45, .6, .7, 20), new THREE.MeshStandardMaterial({color:"#123b4a", emissive:C.cyan, emissiveIntensity:.25, roughness:.5})); body.position.y = .2; g.add(body);
  const stripe = new THREE.Mesh(new THREE.CylinderGeometry(.47, .5, .14, 20), new THREE.MeshStandardMaterial({color:"#eaf6ff", emissive:"#eaf6ff", emissiveIntensity:.3})); stripe.position.y = .3; g.add(stripe);
  const mast = new THREE.Mesh(new THREE.CylinderGeometry(.04, .06, 1.1, 8), new THREE.MeshBasicMaterial({color:"#b9f3ff"})); mast.position.y = 1.1; g.add(mast);
  BUOY.light = new THREE.Mesh(new THREE.SphereGeometry(.2, 16, 12), new THREE.MeshBasicMaterial({color:unread ? C.cyan : "#5c7a86"})); BUOY.light.position.y = 1.72; g.add(BUOY.light);
  for(let i=0;i<3;i++){ const r = new THREE.Mesh(new THREE.RingGeometry(.9, 1.0, 48).rotateX(-Math.PI/2), new THREE.MeshBasicMaterial({color:C.cyan, transparent:true, opacity:0, depthWrite:false})); r.position.y = .02; r.userData.ph = i/3; g.add(r); BUOY.ripples.push(r); }
  const hit = new THREE.Mesh(new THREE.CylinderGeometry(1.4, 1.4, 3, 10), new THREE.MeshBasicMaterial({transparent:true, opacity:0, depthWrite:false, colorWrite:false})); hit.position.y = 1; hit.userData = {pick:{type:"inbox"}}; g.add(hit); pickables.push(hit);
  BUOY.label = makeLabel("buoy", () => openInbox());
  BUOY.label.innerHTML = `<b>Inbox</b><span class="n">${unread==null ? "–" : unread}</span><small>${unread==null ? "Outlook not reachable" : "unread in Outlook"}${draftsPending ? ` · ${draftsPending} drafts` : ""}</small>`;
  $("sUnread").textContent = unread==null ? "–" : unread;
})();

// ---------- the fleet: lead pipeline ----------
const FLEET = {boats:[], center:null};
(function(){ const maxV = Math.max(1, ...LEADS.map(l => l.val)), ca = 2.45; FLEET.center = posAt(ca, 7.6);
  LEADS.slice(0, 12).forEach((L,i) => {
    const g = new THREE.Group(), s = .5 + .55*Math.sqrt(L.val/maxV), won = L.status === "Won";
    const ang = ca + ((i%4) - 1.5)*.22 + (Math.floor(i/4)%2)*.11, rad = 6.2 + Math.floor(i/4)*1.7 + (i%2)*.4;
    g.position.copy(posAt(ang, rad)); g.rotation.y = -ang + Math.PI/2; g.scale.setScalar(s);
    const hs = new THREE.Shape(); hs.moveTo(-1.1, .25); hs.lineTo(1.25, .25); hs.lineTo(.8, -.22); hs.lineTo(-.85, -.22); hs.lineTo(-1.1, .25);
    const hull = new THREE.Mesh(new THREE.ExtrudeGeometry(hs, {depth:.6, bevelEnabled:false}).translate(0, 0, -.3), new THREE.MeshStandardMaterial({color:"#e9e6ff", roughness:.5, emissive:"#5b52b8", emissiveIntensity:.25}));
    hull.position.y = .15; g.add(hull);
    const sg = new THREE.BufferGeometry(); sg.setAttribute("position", new THREE.BufferAttribute(new Float32Array([0,.45,0, 0,2.1,0, .95,.5,0,  0,.45,0, 0,1.7,0, -.75,.5,0]),3)); sg.computeVertexNormals();
    const sc = won ? "#4ade80" : "#fbbf24";
    const sail = new THREE.Mesh(sg, new THREE.MeshStandardMaterial({color:sc, emissive:sc, emissiveIntensity:.55, side:THREE.DoubleSide, roughness:.6})); sail.position.z = 0; g.add(sail);
    const hit = new THREE.Mesh(new THREE.BoxGeometry(3, 3, 2), new THREE.MeshBasicMaterial({transparent:true, opacity:0, depthWrite:false, colorWrite:false})); hit.position.y = 1; hit.userData = {pick:{type:"lead", i:L.i}}; g.add(hit); pickables.push(hit);
    g.userData = {ph:i*1.3, baseY:0}; scene.add(g); FLEET.boats.push(g);
  });
  if(LEADS.length){ const tot = LEADS.reduce((s,l) => s + l.val, 0);
    FLEET.label = makeLabel("fleet", () => openLeads());
    FLEET.label.innerHTML = `<b>Pipeline</b><span class="n">${fmt$(tot)}</span><small>${LEADS.length} lead${LEADS.length===1?"":"s"} offshore</small>`;
    $("pipeTotal").textContent = fmt$(tot); }
})();

// ---------- camera + controls ----------
const controls = new THREE.OrbitControls(camera, canvas);
controls.enableDamping = true; controls.dampingFactor = .08; controls.enablePan = false;
controls.minDistance = 12; controls.maxDistance = 85; controls.minPolarAngle = .3; controls.maxPolarAngle = 1.36;
controls.rotateSpeed = .6; controls.zoomSpeed = .8;
controls.autoRotate = !REDUCED; controls.autoRotateSpeed = .35;
const HOME = () => { const portrait = camera.aspect < 1; return {pos:portrait ? V(0, 42, 64) : V(0, 17, 33), tgt:portrait ? V(0, 0, 1) : V(0, 2, -4)}; };
let fly = null;
function flyTo(pos, tgt, ms = 1100, frame = true){
  if(frame && camera.aspect < 1) pos = tgt.clone().add(pos.clone().sub(tgt).multiplyScalar(1.75));   // phones: the sheet covers the lower part
  fly = {t0:performance.now(), ms, p0:camera.position.clone(), t0v:controls.target.clone(), p1:pos, t1:tgt}; }
const ease = t => t<.5 ? 4*t*t*t : 1 - Math.pow(-2*t+2, 3)/2;
function focusTower(id){ const T = towers[id]; if(!T) return;
  const d = V(-T.pos.x, 0, -T.pos.z).normalize().applyAxisAngle(V(0,1,0), T.a > 0 ? -.45 : .45);
  const tgt = V(T.pos.x, LAND_Y + T.top*.42, T.pos.z), dist = 13 + T.top*1.05;
  const pos = tgt.clone().add(d.multiplyScalar(dist)).add(V(0, 5.5 + T.top*.4, 0));
  flyTo(pos, tgt); }
let idleT = 0, userPaused = false;
const stopSpin = () => { controls.autoRotate = false; idleT = performance.now(); };
controls.addEventListener("start", () => { stopSpin(); fly = null; $("hint").style.opacity = 0; });
$("spinBtn").addEventListener("click", () => { userPaused = !userPaused; controls.autoRotate = !userPaused && !REDUCED; $("spinBtn").textContent = userPaused ? "Spin" : "Pause"; $("spinBtn").setAttribute("aria-pressed", String(!userPaused)); });
$("resetBtn").addEventListener("click", () => { closeSheet(); const h = HOME(); flyTo(h.pos, h.tgt, 1100, false); });
setTimeout(() => $("hint").style.opacity = 0, 7000);

// ---------- picking ----------
const ray = new THREE.Raycaster(); let down = null;
canvas.addEventListener("pointerdown", e => { down = {x:e.clientX, y:e.clientY, t:performance.now()}; });
canvas.addEventListener("pointerup", e => { if(!down) return; const moved = Math.hypot(e.clientX-down.x, e.clientY-down.y), dt = performance.now()-down.t; down = null;
  if(moved > 7 || dt > 600) return;
  const r = canvas.getBoundingClientRect();
  ray.setFromCamera({x:((e.clientX-r.left)/r.width)*2-1, y:-((e.clientY-r.top)/r.height)*2+1}, camera);
  const hit = ray.intersectObjects(pickables, false)[0];
  if(!hit){ closeSheet(); return; }
  const p = hit.object.userData.pick;
  if(p.type === "project") openProject(p.id); else if(p.type === "today") openToday(); else if(p.type === "inbox") openInbox(); else if(p.type === "lead") openLead(p.i); });
canvas.addEventListener("pointermove", e => { if(down || e.pointerType !== "mouse") return;
  const r = canvas.getBoundingClientRect(); ray.setFromCamera({x:((e.clientX-r.left)/r.width)*2-1, y:-((e.clientY-r.top)/r.height)*2+1}, camera);
  canvas.style.cursor = ray.intersectObjects(pickables, false).length ? "pointer" : "grab"; });

// ---------- the sheet ----------
let sheetCtx = null, selTower = null;
function setSel(id){ selTower = id; Object.values(towers).forEach(T => T.label.classList.toggle("sel", T.id === id));
  document.querySelectorAll("#cst .prow").forEach(b => b.classList.toggle("sel", +b.dataset.p === id)); }
function showSheet(hd, bd, ft){ $("sheetHd").innerHTML = hd; $("sheetBd").innerHTML = bd; $("sheetFt").innerHTML = ft || ""; $("sheetFt").style.display = ft ? "" : "none"; $("sheet").hidden = false; stage.classList.add("sheeton"); $("sheetBd").scrollTop = 0; stopSpin(); }
function closeSheet(){ $("sheet").hidden = true; stage.classList.remove("sheeton"); sheetCtx = null; setSel(null); }
$("sheetX").addEventListener("click", closeSheet);
document.addEventListener("keydown", e => { if(e.key === "Escape") closeSheet(); });
const statusBar = c => { const tot = Math.max(1, c.open); return `<div class="sbar">${BANDS.map(([b]) => c[b] ? `<b style="width:${c[b]/tot*100}%;background:${C[b]}"></b>` : "").join("")}</div>`; };
function taskRow(t, showProj){
  const bits = [];
  if(showProj) bits.push(esc(PROJ[t.p].short));
  if(t.band === "late") bits.push(`<span class="r">${t.late}d past due</span>`); else if(t.due) bits.push(t.late === 0 ? "due today" : `due ${fmtDate(t.due)}`);
  if(t.waiting) bits.push(`<span class="a">waiting on ${esc(t.wait || "someone")}${t.stale ? ` · ${t.idle}d quiet` : ""}</span>`);
  if(t.pri === "high") bits.push("high priority");
  if(t.upd) bits.push(`${t.upd} update${t.upd===1?"":"s"}`);
  bits.push("#" + t.id);
  const star = onToday(t.id);
  return `<div class="trow" data-row="${t.id}"><div class="tdesc">${esc(t.desc)}<small>${bits.join(" · ")}</small></div>
    <div class="tact"><button class="ok" data-act="done" data-id="${t.id}" title="Mark done" aria-label="Mark done">✓</button><button data-act="push" data-id="${t.id}" title="Push the due date 3 days" aria-label="Push 3 days">+3d</button><button class="star ${star?"on":""}" data-act="must" data-id="${t.id}" title="${star?"On today's list":"Add to today's list"}" aria-label="Add to today">★</button><a href="/task/${t.id}?back=/" title="Open the task and its log" aria-label="Open task">›</a></div></div>`;
}
function openProject(id, flashId){
  const P = PROJ[id]; if(!P) return; const c = counts(id), list = sortTasks(tasks.filter(t => t.p === id));
  sheetCtx = {type:"project", id}; setSel(id); if(towers[id]) focusTower(id);
  const hd = `<div class="k">Project</div><h3><i style="background:${P.color}"></i>${esc(P.name)}</h3>${statusBar(c)}
    <div class="pills"><span class="pill"><b>${c.open}</b> open</span>${c.late?`<span class="pill" style="color:var(--late)"><b>${c.late}</b> past due</span>`:""}${c.wait?`<span class="pill" style="color:var(--wait)"><b>${c.wait}</b> waiting</span>`:""}<span class="pill"><b>${doneBy[id]||0}</b> completed</span></div>`;
  let bd = "";
  BANDS.forEach(([b,label]) => { const l = list.filter(t => t.band === b); if(!l.length) return;
    bd += `<div class="sec" style="color:${C[b]}"><i style="background:${C[b]}"></i>${label} · ${l.length}</div>` + l.map(t => taskRow(t)).join(""); });
  if(!bd) bd = `<div class="empty">Nothing open here. 🎉</div>`;
  showSheet(hd, bd, `<a href="/projects/${id}">Open the project →</a>`);
  if(flashId) flashRow(flashId);
}
function openList(kind){
  const f = {open:() => true, late:t => t.band === "late", wait:t => t.waiting}[kind];
  const title = {open:"Everything open", late:"Past due", wait:"Waiting on others"}[kind];
  const list = sortTasks(tasks.filter(f)); sheetCtx = {type:"list", kind}; setSel(null);
  const hd = `<div class="k">All projects</div><h3>${title}</h3><div class="pills"><span class="pill"><b>${list.length}</b> item${list.length===1?"":"s"}</span></div>`;
  showSheet(hd, list.map(t => taskRow(t, true)).join("") || `<div class="empty">Nothing here. 🎉</div>`, `<a href="/projects?view=all">Open all tasks →</a>`);
}
function mustRows(){
  if(!MUSTS) return `<p class="note">Couldn't load today's list.</p>`;
  return MUSTS.items.map((m,i) => { const sub = [m.project, m.status!=="done" && m.late>0 ? `<span style="color:var(--late)">${m.late}d overdue</span>` : m.late===0 ? "due today" : "",
      m.rolled ? `<span style="color:${m.flagged?"var(--late)":"var(--wait)"}">rolled ${m.rolled}d${m.flagged?" ⚠":""}</span>` : "", m.task_id ? "" : "one-off"].filter(Boolean).join(" · ");
    return `<div class="mrow ${m.status==="done"?"done":""}">
      <button class="mchk" data-m${m.status==="done"?"undo":"done"}="${m.id}" aria-label="${m.status==="done"?"Mark not done":"Mark done"}">${m.status==="done"?"✓":""}</button>
      <button class="mtxt" data-mopen="${m.id}"><span>${i+1}. ${esc(m.title)}</span>${sub?`<small>${sub}</small>`:""}</button>
      ${m.status==="done" ? "" : `<button class="mact" data-mswap="${m.id}" title="Swap for the next register task" aria-label="Swap">⇄</button><button class="mact" data-mremove="${m.id}" title="Remove from today" aria-label="Remove">✕</button>`}
    </div>`; }).join("") || `<p class="note">Nothing on today's list yet.</p>`;
}
function openToday(){
  sheetCtx = {type:"today"}; setSel(null);
  flyTo(V(0, 8 + LH.top*.55, 16), V(0, LH.top*.45, 0));
  const d = MUSTS ? MUSTS.done : 0, t = MUSTS ? MUSTS.total : 0;
  const hd = `<div class="k" style="color:var(--gold)">The lighthouse</div><h3>Must accomplish today</h3><div class="mprog"><b style="width:${t ? d/t*100 : 0}%"></b></div>
    <div class="pills"><span class="pill"><b>${d}/${t}</b> done</span>${MUSTS && MUSTS.topped_out ? `<span class="pill" style="color:var(--gold)">topped out ✓</span>` : ""}</div>`;
  showSheet(hd, `<div style="padding:4px 4px 0">${mustRows()}</div>`, `<span class="note">Each ring of the lighthouse is one must; it turns gold when it's done.</span>`);
  $("sheetBd").querySelectorAll(".mtxt").forEach(b => b.removeAttribute("data-mopen"));
}
function openInbox(){
  sheetCtx = {type:"inbox"}; setSel(null);
  flyTo(BUOY.pos.clone().add(V(4, 7, 12)), BUOY.pos.clone().add(V(0, 1, 0)));
  const u = INBOX && INBOX.unread;
  const hd = `<div class="k" style="color:var(--cyan)">The buoy</div><h3>Outlook inbox</h3><div class="pills"><span class="pill"><b>${u==null?"–":u}</b> unread</span>${INBOX && INBOX.total!=null ? `<span class="pill"><b>${INBOX.total}</b> total</span>` : ""}<span class="pill"><b>${draftsPending}</b> reply drafts waiting</span></div>`;
  const bd = INBOX ? ((INBOX.recent||[]).map(([f,s,at]) => `<div class="mail">${esc(s)}<small>${esc(f)}${at ? " · " + esc(at.replace("T"," ")) : ""}</small></div>`).join("") || `<div class="empty">No unread mail. Nice.</div>`)
                   : `<div class="empty">Rowan couldn't reach Outlook just now.</div>`;
  showSheet(hd, bd, `<a href="/emails">Review reply drafts →</a><a href="https://outlook.office.com/mail/" target="_blank" rel="noopener">Open Outlook →</a>`);
}
function openLead(i){ const L = LEADS[i]; if(!L) return; sheetCtx = {type:"lead"}; setSel(null);
  const b = FLEET.boats[i]; if(b) flyTo(b.position.clone().add(V(-5, 6, 10)), b.position.clone().add(V(0, .8, 0)));
  showSheet(`<div class="k" style="color:${L.status==="Won"?"#4ade80":"var(--wait)"}">Lead · ${esc(L.status)}</div><h3>${esc(L.name)}</h3>`,
    `<dl class="kv"><dt>Contract value</dt><dd>${L.val ? fmt$(L.val) : "not set"}</dd><dt>Status</dt><dd>${esc(L.status)}</dd></dl><p class="note" style="margin:4px 6px">Bigger boat = bigger contract. Green sail = won, amber = still in play.</p>`,
    `<a href="/leads">Open the lead pipeline →</a>`); }
function openLeads(){ sheetCtx = {type:"leads"}; setSel(null);
  if(FLEET.center) flyTo(FLEET.center.clone().add(V(-6, 9, 13)), FLEET.center.clone().add(V(0, .5, 0)));
  showSheet(`<div class="k" style="color:#4ade80">The fleet</div><h3>Lead pipeline</h3><div class="pills"><span class="pill"><b>${LEADS.length}</b> leads</span><span class="pill"><b>${fmt$(LEADS.reduce((s,l)=>s+l.val,0))}</b> total value</span></div>`,
    LEADS.map(L => `<button class="lrow" data-lead="${L.i}"><span>${esc(L.name)}<br><small>${esc(L.status)}</small></span><span class="v">${L.val ? fmt$(L.val) : "–"}</span></button>`).join(""), `<a href="/leads">Open the lead pipeline →</a>`); }
function flashRow(id){ const r = $("sheetBd").querySelector(`[data-row="${id}"]`); if(!r) return; r.scrollIntoView({block:"center"}); r.classList.add("flash"); setTimeout(() => r.classList.remove("flash"), 1800); }
function refreshSheet(){ if(!sheetCtx || $("sheet").hidden) return; const top = $("sheetBd").scrollTop;
  if(sheetCtx.type === "project") openProject(sheetCtx.id); else if(sheetCtx.type === "list") openList(sheetCtx.kind); else if(sheetCtx.type === "today") openToday(); else return;
  $("sheetBd").scrollTop = top; }

// ---------- actions ----------
function toast(msg){ const t = $("toast"); t.textContent = msg; t.hidden = false; clearTimeout(toast.h); toast.h = setTimeout(() => t.hidden = true, 3200); }
async function post(path, body){
  const r = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body||{}), credentials:"same-origin"});
  return r.json();
}
function retower(pids){ [...new Set(pids)].forEach(p => { if(!towers[p]) return; buildTower(p); towers[p].grow = .82; towers[p].growTo = 1; }); refreshCounts(); }
async function taskAction(act, id, btn){
  const t = tasks.find(x => x.id === id); if(!t) return; const name = short(t.desc, 42);
  if(btn) btn.disabled = true;
  try {
    if(act === "done"){ const j = await post(`/api/task/${id}/done`); if(!j.ok) throw j;
      const row = btn && btn.closest(".trow"); if(row) row.classList.add("gone");
      tasks = tasks.filter(x => x.id !== id); toast(`Done ✓ ${name}`);
      if(onToday(id)) refreshMusts();
      setTimeout(() => { retower([t.p]); refreshSheet(); }, 350);
    } else if(act === "push"){ const j = await post(`/api/task/${id}/push`); if(!j.ok) throw j;
      t.due = j.due || addDays(t.due && t.due > TODAY ? t.due : TODAY, 3); t.touched = TODAY; classify(t);
      toast(`Pushed to ${fmtDate(t.due)}: ${name}`); retower([t.p]); refreshSheet(); flashRow(id);
    } else if(act === "must"){ if(onToday(id)){ toast("Already on today's list."); return; }
      await mustApi("/musts/add", {task_id:id}, j => j.duplicate ? "Already on today's list." : "Added to today ★" + (j.bumped ? ` (bumped: ${short(j.bumped,28)})` : ""));
      refreshSheet();
    }
  } catch(e){ toast((e && e.error) || "That didn't save. Check your connection, or sign in again."); }
  finally { if(btn) btn.disabled = false; }
}
$("sheetBd").addEventListener("click", e => {
  const b = e.target.closest("[data-act]"); if(b){ e.stopPropagation(); taskAction(b.dataset.act, +b.dataset.id, b); return; }
  const l = e.target.closest("[data-lead]"); if(l){ openLead(+l.dataset.lead); return; }
  mustClicks(e); });

// must accomplish (same endpoints as before)
async function mustApi(path, body, okMsg){
  try { const j = await post(path, body);
    if(j.list) applyMusts(j.list);
    toast(j.ok ? (typeof okMsg === "function" ? okMsg(j) : okMsg) : (j.error || "That didn't work."));
    return j;
  } catch(e){ toast("Couldn't reach Rowan. Check your connection and try again."); return null; }
}
function applyMusts(list){ MUSTS = list; renderMusts(); buildLighthouse();
  // checking off a must that came from a task closes that task too
  const closed = MUSTS.items.filter(m => m.status === "done" && m.task_id && tasks.some(t => t.id === m.task_id));
  if(closed.length){ const ps = closed.map(m => tasks.find(t => t.id === m.task_id).p); tasks = tasks.filter(t => !closed.some(m => m.task_id === t.id)); retower(ps); }
  if(sheetCtx && sheetCtx.type !== "project" && sheetCtx.type !== "list") refreshSheet(); }
async function refreshMusts(){ try { const r = await fetch("/musts.json", {credentials:"same-origin"}); applyMusts(await r.json()); } catch(e){} }
function renderMusts(){
  $("mustList").innerHTML = mustRows();
  if(!MUSTS) return;
  $("mustHead").textContent = `${MUSTS.done}/${MUSTS.total}${MUSTS.topped_out ? " · topped out" : ""}`;
  $("mustBar").style.width = (MUSTS.total ? MUSTS.done/MUSTS.total*100 : 0) + "%";
}
const mustById = id => MUSTS && MUSTS.items.find(m => m.id === +id);
function mustClicks(e){
  const b = e.target.closest("[data-mdone],[data-mundo],[data-mswap],[data-mremove],[data-mopen]"); if(!b) return false;
  e.stopPropagation(); const d = b.dataset;
  if(d.mopen){ const m = mustById(d.mopen); if(m && m.task_id){ const t = tasks.find(x => x.id === m.task_id); if(t){ openProject(t.p, t.id); return true; } } openToday(); return true; }
  const kind = d.mdone ? "done" : d.mundo ? "undo" : d.mswap ? "swap" : "remove", id = +(d.mdone||d.mundo||d.mswap||d.mremove), m = mustById(id), name = m ? short(m.title, 40) : "";
  if(kind === "done") mustApi(`/musts/${id}/done`, null, j => j.topped_out ? "Topped out! Everything on today's list is done. 🗼" : `Done: ${name}`);
  if(kind === "undo") mustApi(`/musts/${id}/undo`, null, `Reopened: ${name}`);
  if(kind === "swap") mustApi(`/musts/${id}/swap`, null, j => j.replacement ? `Swapped in: ${short(j.replacement,40)}` : "Swapped out. Nothing left in the register to add.");
  if(kind === "remove") mustApi(`/musts/${id}/remove`, null, `Removed from today: ${name}`);
  return true;
}
$("mustPanel").addEventListener("click", mustClicks);
$("mustAdd").addEventListener("submit", e => { e.preventDefault(); const v = $("mustInput").value.trim(); if(!v) return;
  const id = /^#?\d+$/.test(v) ? +v.replace("#","") : null;
  mustApi("/musts/add", id ? {task_id:id} : {title:v}, j => "Added to today's list" + (j.bumped ? `; bumped: ${short(j.bumped,30)}` : "")).then(j => { if(j && j.ok) $("mustInput").value = ""; }); });

// ---------- company goals ----------
let GOALS = DATA.goals || null, goalOpen = null;      // goalOpen: the goal being edited, "new", or null
const gNum = (v, unit) => (unit === "$" ? "$" : "") + v.toLocaleString("en-US", {maximumFractionDigits:2}) + (unit === "%" ? "%" : "");
const gDate = d => fmtDate(d) + (+d.slice(0,4) === GOALS.year ? "" : ", " + d.slice(0,4));
const GKINDS = [["reach","Reach a number"],["build","Build up, checked each quarter"],["limit","Stay at or under a number"]];
const goalForm = () => $("goalList").querySelector("form");
function goalFormHtml(g, typed){
  const v = typed || (g ? {title:g.title, kind:g.kind, target:g.target==null ? "" : gNum(g.target, g.unit), progress:g.progress==null ? "" : gNum(g.progress, g.unit), due:g.due||"", year:GOALS.year,
                              ...Object.fromEntries(g.quarters.map((q,i) => ["q"+(i+1), q==null ? "" : gNum(q, g.unit)]))}
                        : {title:"", kind:"reach", target:"", progress:"", due:"", year:GOALS.year, q1:"", q2:"", q3:""});
  const field = (label, name, extra, cls) => `<label class="${cls||""}">${label}<input name="${name}" value="${esc(v[name])}" autocomplete="off" ${extra||""}></label>`;
  return `<form class="gform">${field("Goal", "title", 'required maxlength="200"', "wide")}
    <label class="wide">Type<select name="kind">${GKINDS.map(([k,t]) => `<option value="${k}"${k === v.kind ? " selected" : ""}>${t}</option>`).join("")}</select></label>
    ${field("Number", "target", 'placeholder="$, % or a count"')}${field("So far", "progress", 'placeholder="0"')}
    <div class="gq wide"${v.kind === "build" ? "" : " hidden"}>${field("By Mar 31", "q1", 'placeholder="even"')}${field("By Jun 30", "q2", 'placeholder="even"')}${field("By Sep 30", "q3", 'placeholder="even"')}
      <p class="note">Running totals. Leave all three blank for even quarters.</p></div>
    ${field("By", "due", 'type="date"')}${field("Year", "year", 'type="number" min="2000" max="2100" required')}
    <p class="note wide">Leave the number out for a goal you just check off.</p>
    <div class="gbtns wide"><button type="submit" class="chip on">${g ? "Save" : "Add"}</button><button type="button" class="chip" data-gcancel>Cancel</button>${g ? `<button type="button" class="chip gdel" data-gremove="${g.id}">Remove</button>` : ""}</div></form>`;
}
function goalRow(g, typed){
  const open = goalOpen === g.id, hasNum = g.target != null, bits = [];
  const limit = g.kind === "limit", cp = g.checkpoint;
  if(hasNum && g.progress == null) bits.push(`${limit ? "limit" : "goal"} ${gNum(g.target, g.unit)}, nothing entered yet`);
  else if(hasNum) bits.push(limit ? `${gNum(g.progress, g.unit)} so far, limit ${gNum(g.target, g.unit)}` : `${gNum(g.progress, g.unit)} of ${gNum(g.target, g.unit)}`);
  if(g.reached) bits.push(`<span class="g">${limit ? "held" : "reached"}</span>`);
  else {
    if(cp) bits.push(cp.behind ? `<span class="r">${gNum(cp.amount, g.unit)} was due ${gDate(cp.date)}</span>` : `next: ${gNum(cp.amount, g.unit)} by ${gDate(cp.date)}`);
    if(g.due) bits.push(`${g.late ? '<span class="r">was due' : "<span>by"} ${gDate(g.due)}</span>`);
  }
  const side = limit ? (g.over ? `<span class="gpct r">over</span>` : g.reached ? "" : g.progress == null ? "" : `<span class="gpct">holding</span>`) : hasNum && g.progress != null ? `<span class="gpct">${g.pct}%</span>` : "";
  return `<div class="goal ${g.reached ? "reached" : ""} ${limit ? "limit" : ""} ${g.over ? "over" : ""}"><div class="gtop">
      ${hasNum ? "" : `<button class="gchk" data-g${g.reached ? "undo" : "done"}="${g.id}" aria-label="${g.reached ? "Mark not reached" : "Mark reached"}: ${esc(g.title)}">${g.reached ? "✓" : ""}</button>`}
      <button class="gmain" data-gopen="${g.id}" aria-expanded="${open}"><span>${esc(g.title)}</span>${side}${bits.length ? `<small>${bits.join(" · ")}</small>` : ""}</button></div>
    ${hasNum ? `<div class="gbar"><b style="width:${g.pct}%"></b>${g.kind === "build" ? [1,2,3].map(n => `<i style="left:${g.quarters[0] == null ? n*25 : g.quarters[n-1]/g.target*100}%"></i>`).join("") : ""}</div>` : ""}${open ? goalFormHtml(g, typed) : ""}</div>`;
}
function renderGoals(keepTyped){
  const typed = keepTyped && goalForm() ? Object.fromEntries(new FormData(goalForm())) : null;
  $("goalMsg").textContent = ""; $("goalNew").hidden = !GOALS || goalOpen === "new";
  if(!GOALS){ $("goalList").innerHTML = `<p class="note">Couldn't load your goals.</p>`; return; }
  $("goalTitle").textContent = `Company goals ${GOALS.year}`;
  $("goalHead").textContent = GOALS.total ? `${GOALS.reached}/${GOALS.total} reached` : "";
  $("goalStat").innerHTML = `<b>${GOALS.total ? `${GOALS.reached}/${GOALS.total}` : "–"}</b>${GOALS.year} goals`;
  $("goalYears").hidden = GOALS.years.length < 2;
  $("goalYears").innerHTML = GOALS.years.map(y => `<button class="chip ${y === GOALS.year ? "on" : ""}" data-gyear="${y}" aria-pressed="${y === GOALS.year}">${y}</button>`).join("");
  $("goalList").innerHTML = (GOALS.items.map(g => goalRow(g, typed)).join("") || (goalOpen === "new" ? "" : `<p class="note">No goals for ${GOALS.year} yet.</p>`))
    + (goalOpen === "new" ? `<div class="goal">${goalFormHtml(null, typed)}</div>` : "");
}
async function goalApi(path, body){       // true once it's saved; otherwise says why and leaves the form as it was
  try { const j = await post(path, {year:GOALS.year, ...body});
    if(!j.ok){ $("goalMsg").textContent = j.error || "That didn't save."; return false; }
    GOALS = j.list; return true;
  } catch(e){ $("goalMsg").textContent = "That didn't save. Check your connection, or sign in again."; return false; }
}
$("goalNew").addEventListener("click", () => { goalOpen = "new"; renderGoals(); goalForm().elements.title.focus(); });
$("goalStat").addEventListener("click", () => $("goalPanel").scrollIntoView({behavior:"smooth", block:"center"}));
$("goalPanel").addEventListener("click", async e => {
  const b = e.target.closest("[data-gopen],[data-gdone],[data-gundo],[data-gyear],[data-gcancel],[data-gremove]"); if(!b) return;
  const d = b.dataset;
  if(d.gopen){ goalOpen = goalOpen === +d.gopen ? null : +d.gopen; renderGoals(); }
  else if(d.gcancel !== undefined){ goalOpen = null; renderGoals(); }
  else if(d.gdone || d.gundo){ if(await goalApi(`/goals/${d.gdone || d.gundo}/${d.gdone ? "done" : "undo"}`)) renderGoals(true); }
  else if(d.gremove){ const g = GOALS.items.find(x => x.id === +d.gremove);
    if(g && confirm(`Remove "${g.title}"? This can't be undone.`) && await goalApi(`/goals/${g.id}/remove`)){ goalOpen = null; renderGoals(); } }
  else { try { const r = await fetch(`/goals.json?year=${d.gyear}`, {credentials:"same-origin"}); GOALS = await r.json(); goalOpen = null; renderGoals(); }
    catch(err){ $("goalMsg").textContent = "Couldn't load that year. Check your connection and try again."; } }
});
$("goalPanel").addEventListener("change", e => { if(e.target.name === "kind") goalForm().querySelector(".gq").hidden = e.target.value !== "build"; });
$("goalPanel").addEventListener("submit", async e => { e.preventDefault(); const btn = e.target.querySelector("[type=submit]"); btn.disabled = true;
  if(await goalApi(goalOpen === "new" ? "/goals/add" : `/goals/${goalOpen}/update`, Object.fromEntries(new FormData(e.target)))){ goalOpen = null; renderGoals(); }
  else btn.disabled = false; });

// ---------- rail + header ----------
function refreshCounts(){
  const all = tasks.length, late = tasks.filter(t => t.band === "late").length, wait = tasks.filter(t => t.waiting).length;
  $("sOpen").textContent = all; $("sLate").textContent = late; $("sWait").textContent = wait;
  $("helloSub").textContent = late ? `${late} past due across ${new Set(tasks.filter(t=>t.band==="late").map(t=>t.p)).size} project${new Set(tasks.filter(t=>t.band==="late").map(t=>t.p)).size===1?"":"s"} · ${all} open in total` : `Nothing past due · ${all} open in total`;
  $("projList").innerHTML = arranged.slice().sort((a,b) => counts(b).open - counts(a).open).map(id => { const P = PROJ[id], c = counts(id);
    return `<button class="prow ${selTower===id?"sel":""}" data-p="${id}"><i style="background:${P.color}"></i><span>${esc(P.short)}</span>${statusBar(c)}<span class="n">${c.open}</span></button>`; }).join("");
}
$("projList").addEventListener("click", e => { const b = e.target.closest("[data-p]"); if(!b) return; openProject(+b.dataset.p); if(innerWidth <= 900) stage.scrollIntoView({behavior:"smooth"}); });
$("leadList").innerHTML = LEADS.slice(0, 8).map(L => `<button class="lrow" data-lead="${L.i}"><span>${esc(short(L.name, 34))}<br><small>${esc(L.status)}</small></span><span class="v">${L.val ? fmt$(L.val) : "–"}</span></button>`).join("") || `<p class="note">No open leads.</p>`;
$("leadList").addEventListener("click", e => { const b = e.target.closest("[data-lead]"); if(b){ openLead(+b.dataset.lead); if(innerWidth <= 900) stage.scrollIntoView({behavior:"smooth"}); } });
document.querySelectorAll("#cst [data-list]").forEach(b => b.addEventListener("click", () => openList(b.dataset.list)));
document.querySelectorAll("#cst [data-open]").forEach(b => b.addEventListener("click", () => b.dataset.open === "today" ? openToday() : openInbox()));
(function(){ const h = new Date().getHours(); $("hello").firstChild.textContent = (h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening") + ", James"; })();

// ---------- search ----------
let hits = [], hiIdx = 0;
function runSearch(){ const q = $("q").value.trim().toLowerCase(), box = $("results");
  if(q.length < 2){ box.hidden = true; return; }
  hits = [];
  arranged.forEach(id => { if(PROJ[id].name.toLowerCase().includes(q) || PROJ[id].short.toLowerCase().includes(q)) hits.push({k:"p", id, t:PROJ[id].name, s:`Project · ${counts(id).open} open`}); });
  tasks.forEach(t => { if(t.desc.toLowerCase().includes(q) || (t.wait||"").toLowerCase().includes(q) || String(t.id) === q.replace("#","")) hits.push({k:"t", id:t.id, t:t.desc, s:`${PROJ[t.p].short} · #${t.id}${t.band==="late"?` · ${t.late}d past due`:""}`}); });
  LEADS.forEach(L => { if(L.name.toLowerCase().includes(q)) hits.push({k:"l", id:L.i, t:L.name, s:`Lead · ${L.status}${L.val?" · "+fmt$(L.val):""}`}); });
  hits = hits.slice(0, 14); hiIdx = 0;
  box.innerHTML = hits.map((h,i) => `<button data-h="${i}" class="${i===0?"hi":""}" role="option">${esc(short(h.t, 70))}<small>${esc(h.s)}</small></button>`).join("") || `<div class="empty">No matches.</div>`;
  box.hidden = false; }
function choose(h){ $("results").hidden = true; $("q").blur(); if(!h) return;
  if(h.k === "p") openProject(h.id); else if(h.k === "l") openLead(h.id); else { const t = tasks.find(x => x.id === h.id); if(t) openProject(t.p, t.id); } }
$("q").addEventListener("input", runSearch);
$("q").addEventListener("keydown", e => { const btns = [...$("results").querySelectorAll("button")]; if(!btns.length) return;
  if(e.key === "ArrowDown" || e.key === "ArrowUp"){ e.preventDefault(); hiIdx = (hiIdx + (e.key === "ArrowDown" ? 1 : -1) + btns.length) % btns.length; btns.forEach((b,i) => b.classList.toggle("hi", i === hiIdx)); }
  else if(e.key === "Enter"){ e.preventDefault(); choose(hits[hiIdx]); } });
$("results").addEventListener("click", e => { const b = e.target.closest("[data-h]"); if(b) choose(hits[+b.dataset.h]); });
document.addEventListener("click", e => { if(!e.target.closest("#cst .search")) $("results").hidden = true; });

// ---------- render loop ----------
let composer = null, bloom = null;
try { if(THREE.EffectComposer && THREE.UnrealBloomPass){
  composer = new THREE.EffectComposer(renderer); composer.addPass(new THREE.RenderPass(scene, camera));
  bloom = new THREE.UnrealBloomPass(new THREE.Vector2(256, 256), .55, .35, .62); composer.addPass(bloom); } } catch(e){ composer = null; console.warn("bloom off", e); }
let fitted = false;
function resize(){ const r = stage.getBoundingClientRect(); if(!r.width) return;
  renderer.setSize(r.width, r.height, false); camera.aspect = r.width / r.height; camera.updateProjectionMatrix();
  if(composer){ composer.setPixelRatio(Math.min(window.devicePixelRatio||1, 2)); composer.setSize(r.width, r.height); }
  if(!fitted){ const h = HOME(); camera.position.copy(h.pos).add(V(0, 6, 14)); controls.target.copy(h.tgt); flyTo(h.pos, h.tgt, 2200, false); fitted = true; } }
new ResizeObserver(resize).observe(stage); resize();

const wp = new THREE.Vector3();
function placeLabels(){
  const r = stage.getBoundingClientRect(), W = r.width, H = r.height, list = [], toolsH = document.querySelector("#cst .tools").offsetHeight + 10;
  const add = (el, v, prio) => { wp.copy(v).project(camera); const behind = wp.z > 1;
    const x = (wp.x+1)/2*W, y = (1-wp.y)/2*H; if(!el.lw){ el.lw = el.offsetWidth || 90; el.lh = el.offsetHeight || 30; }
    list.push({el, x, y, prio, behind, dist:camera.position.distanceTo(v)}); };
  Object.values(towers).forEach(T => add(T.label, V(T.pos.x, LAND_Y + T.top*(T.s||0) + .35, T.pos.z), (T.id === selTower ? 1000 : 0) + T.c.late*20 + T.c.open));
  if(LH.label) add(LH.label, V(0, .5 + LH.top + .3, 0), 900);
  if(BUOY.label) add(BUOY.label, BUOY.pos.clone().setY(2.2), 500);
  if(FLEET.label) add(FLEET.label, FLEET.center.clone().setY(2.6), 400);
  list.sort((a,b) => b.prio - a.prio || a.dist - b.dist);
  const placed = [];
  list.forEach(o => { o.x = Math.min(W - o.el.lw/2 - 4, Math.max(o.el.lw/2 + 4, o.x)); o.y = Math.max(o.el.lh + (stage.classList.contains("sheeton") && W <= 900 ? 8 : toolsH + 6), o.y); const x0 = o.x - o.el.lw/2, y0 = o.y - o.el.lh, x1 = x0 + o.el.lw, y1 = o.y;
    const out = o.behind || x1 < 0 || x0 > W || y1 < 0 || y0 > H;
    const clash = placed.some(p => x0 < p[2]+4 && x1 > p[0]-4 && y0 < p[3]+3 && y1 > p[1]-3);
    const hide = out || clash; o.el.classList.toggle("off", hide);
    if(!hide){ placed.push([x0,y0,x1,y1]); o.el.style.transform = `translate(${o.x.toFixed(1)}px,${o.y.toFixed(1)}px) translate(-50%,-100%)`; } });
}
const clock = new THREE.Clock(); let viewShift = 0;
function frame(){
  const t = clock.getElapsedTime(), now = performance.now();
  waterMat.uniforms.uTime.value = t;
  const r0 = stage.getBoundingClientRect(), want = (camera.aspect < 1 && !$("sheet").hidden) ? $("sheet").offsetHeight/2 : 0;
  viewShift += (want - viewShift)*.12;
  if(Math.abs(viewShift) > .5){ camera.setViewOffset(r0.width, r0.height, 0, viewShift, r0.width, r0.height); } else if(camera.view && camera.view.enabled){ camera.clearViewOffset(); }
  if(fly){ const k = Math.min(1, (now - fly.t0) / fly.ms), e = ease(k); camera.position.lerpVectors(fly.p0, fly.p1, e); controls.target.lerpVectors(fly.t0v, fly.t1, e); if(k >= 1) fly = null; }
  if(!controls.autoRotate && !userPaused && !REDUCED && $("sheet").hidden && !fly && now - idleT > 25000) controls.autoRotate = true;
  controls.update();
  Object.values(towers).forEach(T => {
    if(t > T.delay && T.grow < T.growTo){ T.grow = Math.min(T.growTo, T.grow + (T.growTo - T.grow)*.06 + .004); }
    const s = Math.max(.001, ease(Math.min(1, T.grow))); T.s = s; T.grp.scale.y = s; T.mirror.scale.y = -s;
    if(T.beacon){ const k = T.c.late ? 1 + .25*Math.sin(t*3 + T.a*5) : 1; T.beacon.scale.set(k, k/Math.max(.3, s), k); }
    if(T.beam) T.beam.material.uniforms.uTime.value = t;
  });
  LH.beamPivot.rotation.y = REDUCED ? .6 : t*.55;
  BUOY.light.material.color.set(INBOX && INBOX.unread ? (Math.sin(t*3) > 0 ? C.cyan : "#2f8fa3") : "#5c7a86");
  BUOY.grp.position.y = Math.sin(t*1.4)*.06; BUOY.grp.rotation.z = Math.sin(t*1.1)*.05;
  BUOY.ripples.forEach(r => { const p = ((t*.35 + r.userData.ph) % 1); r.scale.setScalar(.6 + p*2.4); r.material.opacity = INBOX && INBOX.unread ? (1-p)*.5 : 0; });
  FLEET.boats.forEach(b => { const ph = b.userData.ph; b.position.y = Math.sin(t*1.2 + ph)*.09; b.rotation.z = Math.sin(t*.9 + ph)*.06; b.rotation.x = Math.sin(t*.7 + ph)*.04; });
  if(composer) composer.render(); else renderer.render(scene, camera);
  placeLabels();
  requestAnimationFrame(frame);
}
buildLighthouse(); renderMusts(); refreshCounts(); frame(); renderGoals();

// refresh the data every 10 minutes when you're not in the middle of something
setInterval(() => { if($("sheet").hidden && goalOpen === null && document.activeElement !== $("q") && document.activeElement !== $("mustInput")) location.reload(); }, 600000);
})();
</script>
"""
