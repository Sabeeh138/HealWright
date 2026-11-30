// HealWright live commentary panel (watch mode only).
//
// A pure VIEW of the Python engine's state: it contains no text, numbers or timing of its
// own. The engine pushes its complete state with render(state) after every backend event;
// the panel diffs it against what is already on screen and animates only what changed
// (new feed lines slide in, meters glide to new values, a new stage crossfades). Nothing is
// re-created on an update, so nothing flickers.
//
// Invisible to HealWright: everything lives in a CLOSED shadow root (extract.js and the
// page-state node count see one constant host element), clicks pass through except on its
// two buttons, and it fades out only while the AI model's screenshot is taken.
() => {
  if (window.__hwPanel) return true;
  const host = document.createElement("div");
  host.setAttribute("data-healwright-commentary", "");
  host.setAttribute("aria-hidden", "true");
  host.style.cssText = "position:fixed;top:72px;right:16px;width:420px;z-index:2147483646;" +
    "pointer-events:none;transition:opacity 120ms ease";
  const root = host.attachShadow({ mode: "closed" });
  root.innerHTML = `
<style>
:host{all:initial}
*{box-sizing:border-box}
.card{--accent:#475569;font-family:"Segoe UI",system-ui,-apple-system,sans-serif;color:#0f172a;
  background:rgba(255,255,255,.97);border:1px solid #e2e8f0;border-radius:16px;
  box-shadow:0 18px 48px rgba(15,23,42,.16),0 2px 6px rgba(15,23,42,.05);
  padding:16px 18px 14px;height:min(760px,calc(100vh - 88px));display:flex;flex-direction:column;gap:12px}
.head{display:flex;align-items:center;gap:12px}
.bot{width:42px;height:42px;flex:none;animation:float 5s ease-in-out infinite}
.bot .accent{transition:fill .5s ease,stroke .5s ease}
.name{font-weight:700;font-size:15px}
.sub{font-size:12px;color:#64748b;display:flex;align-items:center;gap:6px}
.dot{width:7px;height:7px;border-radius:50%;background:var(--accent);transition:background .5s}
.mode{font-weight:600}
.step{margin-left:auto;font-size:12px;font-weight:600;color:#475569;background:#f1f5f9;border-radius:999px;padding:4px 10px;white-space:nowrap}
.bar{display:flex;gap:4px}
.seg{flex:1;height:4px;border-radius:2px;background:#e2e8f0;transition:background .4s ease}
.seg.done{background:#94a3b8}.seg.current{background:var(--accent)}.seg.skipped{opacity:.4}
.stages{display:flex;justify-content:space-between;font-size:10.5px;color:#94a3b8;margin-top:-6px}
.stages span{transition:color .4s}
.stages span.current{color:var(--accent);font-weight:700}
.callout{border-radius:12px;padding:12px 14px;background:#f8fafc;border:1px solid #e2e8f0;border-left:4px solid var(--accent);
  transition:opacity .18s ease,transform .18s ease,border-color .5s ease,background .5s ease;min-height:112px}
.callout.thinking{background:color-mix(in srgb,var(--accent) 6%,white)}
.callout.out{opacity:0;transform:translateY(-4px)}
.kind{font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:var(--accent);margin-bottom:4px;transition:color .5s}
.title{font-size:15px;font-weight:700;margin-bottom:4px}
.caption{font-size:17px;line-height:1.45;font-weight:500;transition:opacity .25s ease}
.caption.swap{opacity:0}
.meters{display:flex;flex-direction:column;gap:6px;overflow:hidden;transition:max-height .35s ease;max-height:0}
.meters.on{max-height:200px}
.meter{display:grid;grid-template-columns:22px 1fr 44px;align-items:center;column-gap:8px;font-size:12.5px;
  animation:enter .35s ease both;transition:color .3s}
.meter .rank{color:#94a3b8;font-weight:600}
.meter .lbl{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.meter .track{grid-column:2;height:5px;border-radius:3px;background:#e2e8f0;overflow:hidden;margin-top:3px}
.meter .fill{height:100%;width:0;border-radius:3px;background:var(--accent);transition:width .7s cubic-bezier(.2,.8,.2,1),background .3s}
.meter .pct{grid-row:1 / span 2;grid-column:3;text-align:right;font-variant-numeric:tabular-nums;font-weight:600}
.meter.rejected{color:#dc2626}.meter.rejected .lbl{text-decoration:line-through}.meter.rejected .fill{background:#dc2626}
.meter.chosen{color:#15803d}.meter.chosen .fill{background:#16a34a}
.feedwrap{flex:1;min-height:0;display:flex;flex-direction:column}
.feedhead{font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:#94a3b8;margin-bottom:6px;display:flex;justify-content:space-between}
.feed{flex:1;min-height:0;overflow:hidden;display:flex;flex-direction:column;justify-content:flex-end;gap:5px;
  -webkit-mask-image:linear-gradient(to bottom,transparent 0,#000 28px);mask-image:linear-gradient(to bottom,transparent 0,#000 28px)}
.item{display:grid;grid-template-columns:52px 1fr;column-gap:8px;font-size:12.5px;line-height:1.4;animation:enter .35s ease both}
.item .t{color:#94a3b8;font-variant-numeric:tabular-nums;text-align:right}
.item .tx{color:#334155}
.item .tech{grid-column:2;font-family:Consolas,ui-monospace,monospace;font-size:11.5px;color:#64748b;white-space:pre-wrap;word-break:break-all}
.item.ok .tx{color:#15803d}.item.bad .tx{color:#b91c1c}.item.ai .tx{color:#1d4ed8}
.report{border-radius:12px;border:1px solid #e2e8f0;overflow:hidden;animation:enter .45s ease both}
.verdict{display:flex;align-items:center;gap:10px;padding:10px 14px;color:#fff;font-weight:700;font-size:14.5px}
.verdict .badge{background:rgba(255,255,255,.22);border-radius:6px;padding:2px 8px;font-size:12.5px;letter-spacing:.06em}
.rows{padding:8px 14px 10px;display:grid;grid-template-columns:auto 1fr;gap:5px 12px;font-size:12.5px}
.rows .k{color:#64748b}.rows .v{font-weight:500}
.foot{display:flex;align-items:center;gap:8px;font-size:11.5px;color:#94a3b8}
.foot button{pointer-events:auto;font:inherit;font-size:12px;font-weight:600;color:#334155;background:#f1f5f9;border:1px solid #e2e8f0;border-radius:8px;padding:4px 10px;cursor:pointer}
.paused{margin-left:auto;color:#dc2626;font-weight:700;opacity:0;transition:opacity .2s}
.paused.on{opacity:1}
.ant.pulse{animation:pulse 1.2s ease-in-out infinite}
.eyes{transform-origin:24px 22px;animation:blink 6s infinite}
@keyframes enter{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes blink{0%,95%,100%{transform:scaleY(1)}97.5%{transform:scaleY(.1)}}
.instant *{animation:none!important;transition:none!important}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
<div class="card" id="card">
  <div class="head">
    <svg class="bot" viewBox="0 0 48 48" aria-hidden="true">
      <line x1="24" y1="5" x2="24" y2="11" stroke="#334155" stroke-width="1.6" stroke-linecap="round"/>
      <circle id="ant" class="ant accent" cx="24" cy="4.5" r="2.6"/>
      <rect x="8" y="11" width="32" height="25" rx="8" fill="#0f172a"/>
      <rect id="screen" class="accent" x="11.5" y="14.5" width="25" height="15" rx="4.5" fill="#111827" stroke-width="1.2"/>
      <g class="eyes"><path id="eyes" class="accent" fill="none" stroke-width="2" stroke-linecap="round"/></g>
      <rect x="18" y="36" width="12" height="4" rx="2" fill="#334155"/>
      <rect x="13" y="40" width="22" height="4" rx="2" fill="#cbd5e1"/>
    </svg>
    <div><div class="name">HealWright</div><div class="sub"><span class="dot"></span><span class="mode" id="mode"></span></div></div>
    <div class="step" id="step"></div>
  </div>
  <div class="bar" id="bar"></div>
  <div class="stages" id="stages"></div>
  <div class="callout" id="callout"><div class="kind" id="kind"></div><div class="title" id="title"></div><div class="caption" id="caption"></div></div>
  <div class="meters" id="meters"></div>
  <div id="report"></div>
  <div class="feedwrap"><div class="feedhead"><span>Engine activity, live</span><span id="clock"></span></div><div class="feed" id="feed"></div></div>
  <div class="foot"><button id="pause" type="button">Pause</button><button id="next" type="button">Next</button><span>Space / &rarr;</span><span class="paused" id="paused">Paused</span></div>
</div>`;
  const $ = (id) => root.getElementById(id);
  const card = $("card");
  const state = { paused: false, skip: false, typing: false };
  const accents = { neutral: "#475569", analysing: "#2563eb", alert: "#d97706", confirmed: "#16a34a", failed: "#dc2626" };
  const eyes = { neutral: "M17 22h4M27 22h4", analysing: "M19 22h4M29 22h4", alert: "M19 20v4M29 20v4",
    confirmed: "M17 23l2-2 2 2M27 23l2-2 2 2", failed: "M17 21l4 2M31 21l-4 2" };
  const mk = (tag, cls, text) => { const d = document.createElement(tag); if (cls) d.className = cls;
    if (text !== undefined && text !== null) d.textContent = text; return d; };
  let last = { stageKey: null, caption: null, chipsKey: "", feedIds: new Set(), reportKey: null };

  const setMood = (mood) => {
    const c = accents[mood] || accents.neutral;
    card.style.setProperty("--accent", c);
    $("ant").setAttribute("fill", c);
    $("screen").setAttribute("stroke", c);
    $("eyes").setAttribute("stroke", c);
    $("eyes").setAttribute("d", eyes[mood] || eyes.neutral);
    $("ant").classList.toggle("pulse", mood === "analysing");
  };
  const setChips = (chips) => {
    const key = chips.map((c) => c.label).join("|");
    if (key !== last.chipsKey) {
      $("bar").replaceChildren(...chips.map(() => mk("div", "seg")));
      $("stages").replaceChildren(...chips.map((c) => mk("span", "", c.label)));
      last.chipsKey = key;
    }
    chips.forEach((c, i) => { $("bar").children[i].className = "seg " + c.state; $("stages").children[i].className = c.state; });
  };
  const fillCallout = (s) => {
    const callout = $("callout");
    callout.className = "callout " + s.kind;
    $("kind").textContent = s.kind === "thinking" ? "Analysing" : "Update";
    $("title").textContent = s.title;
    $("caption").textContent = s.caption;
  };
  const setCallout = (s, instant) => {
    if (instant || last.stageKey === null) { fillCallout(s); }
    else if (s.stageKey !== last.stageKey) {
      const callout = $("callout");
      callout.classList.add("out");
      setTimeout(() => { fillCallout(s); callout.classList.remove("out"); }, 180);
    } else if (s.caption !== last.caption) {
      const cap = $("caption");
      cap.classList.add("swap");
      setTimeout(() => { cap.textContent = s.caption; cap.classList.remove("swap"); }, 250);
    }
    last.stageKey = s.stageKey; last.caption = s.caption;
  };
  const setMeters = (meters) => {
    const box = $("meters");
    box.classList.toggle("on", meters.length > 0);
    const rows = new Map(Array.from(box.children).map((r) => [r.dataset.rank, r]));
    for (const m of meters) {
      let row = rows.get(String(m.rank));
      if (!row) {
        row = mk("div", "meter"); row.dataset.rank = String(m.rank);
        row.append(mk("span", "rank", `#${m.rank}`), mk("span", "lbl"), mk("span", "pct"));
        const track = mk("div", "track"); track.appendChild(mk("div", "fill")); row.appendChild(track);
        box.appendChild(row);
      }
      row.querySelector(".lbl").textContent = m.label;
      row.querySelector(".pct").textContent = `${Math.round(m.value * 100)}%`;
      row.classList.toggle("rejected", !!m.rejected);
      row.classList.toggle("chosen", !!m.chosen);
      const fill = row.querySelector(".fill");
      requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = `${Math.round(m.value * 100)}%`; }));
      rows.delete(String(m.rank));
    }
    for (const r of rows.values()) r.remove();
  };
  const setFeed = (feed) => {
    const box = $("feed");
    for (const f of feed) {
      if (last.feedIds.has(f.id)) continue;
      last.feedIds.add(f.id);
      const item = mk("div", "item " + (f.kind || ""));
      item.append(mk("span", "t", f.t), mk("span", "tx", f.text));
      if (f.tech) item.appendChild(mk("span", "tech", f.tech));
      box.appendChild(item);
    }
    while (box.children.length > 14) box.removeChild(box.firstChild);
  };
  const setReport = (r) => {
    const box = $("report");
    const key = r ? JSON.stringify(r) : null;
    if (key === last.reportKey) return;
    last.reportKey = key;
    box.replaceChildren();
    if (!r) return;
    const rep = mk("div", "report");
    const v = mk("div", "verdict"); v.style.background = r.color;
    v.append(mk("span", "badge", r.badge), mk("span", "", r.headline));
    const rows = mk("div", "rows");
    for (const [k, val] of r.rows) rows.append(mk("div", "k", k), mk("div", "v", val));
    rep.append(v, rows); box.appendChild(rep);
  };
  const render = (s) => {
    const instant = !last.rendered;  // first render after a page load: restore, no animation
    if (instant) card.classList.add("instant");
    setMood(s.mood);
    $("mode").textContent = s.mode;
    $("step").textContent = s.step;
    $("clock").textContent = s.clock || "";
    setChips(s.chips);
    setCallout(s, instant);
    setMeters(s.meters || []);
    setReport(s.report);
    setFeed(s.feed || []);
    if (instant) requestAnimationFrame(() => requestAnimationFrame(() => card.classList.remove("instant")));
    last.rendered = true;
  };
  const togglePause = () => { state.paused = !state.paused; $("paused").classList.toggle("on", state.paused);
    $("pause").textContent = state.paused ? "Resume" : "Pause"; };
  $("pause").addEventListener("click", (e) => { e.stopPropagation(); togglePause(); });
  $("next").addEventListener("click", (e) => { e.stopPropagation(); state.skip = true; if (state.paused) togglePause(); });
  window.addEventListener("keydown", (e) => {
    if (state.typing) return;
    if (e.code === "Space") { togglePause(); e.preventDefault(); e.stopImmediatePropagation(); }
    else if (e.code === "ArrowRight") { state.skip = true; if (state.paused) togglePause();
      e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);
  window.__hwPanel = {
    render,
    poll() { const s = { paused: state.paused, skip: state.skip }; state.skip = false; return s; },
    typing(on) { state.typing = !!on; },
    hide() { host.style.transition = "none"; host.style.opacity = "0"; },
    show() { host.style.transition = "opacity 160ms ease"; host.style.opacity = "1"; },
    mount() { if (!host.isConnected) (document.body || document.documentElement).appendChild(host); },
  };
  window.__hwPanel.mount();
  return true;
}
