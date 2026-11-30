"""On-page overlays for ``healwright live --watch``, and the demo-pause accounting.

The engine calls :func:`emit` at each heal stage. With nothing installed (every normal
run, every test, the benchmark) ``emit`` returns at once and :func:`work_clock` is
exactly ``time.monotonic``. The live pytest plugin installs a director
(``healwright.live.show.Director``) only in watch mode.

Rules that keep the heal itself unchanged:
- ``emit`` NEVER raises (any overlay failure is logged and ignored);
- every overlay node lives in one ``position: fixed`` host with
  ``pointer-events: none``, ``aria-hidden`` and no roles, so it is never a candidate
  and never intercepts a click;
- the host is hidden while the engine snapshots the page and while Tier 2 takes its
  screenshot (the AI must not see our badges);
- nothing is added or removed between the live action's before- and after-state reads;
- every demo pause is added to :func:`paused_total`; the engine's clock subtracts it,
  so pauses never count towards the heal deadline or the reported timings.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Protocol

from playwright.sync_api import Page

log = logging.getLogger("healwright.live")

_paused_s = 0.0


def add_paused(seconds: float) -> None:
    global _paused_s
    _paused_s += max(0.0, seconds)


def paused_total() -> float:
    """Seconds spent in demo pauses so far in this process (0 outside watch mode)."""
    return _paused_s


def work_clock() -> float:
    """``time.monotonic`` minus demo pauses: the engine's clock."""
    return time.monotonic() - _paused_s


JS = r"""
(() => {
  if (window.__hwOverlay) return;
  const host = document.createElement("div");
  host.setAttribute("data-healwright-overlay", "");
  host.setAttribute("aria-hidden", "true");
  host.style.cssText = "position:fixed;inset:0;pointer-events:none;z-index:2147483647;" +
    "font:600 15px/1.3 system-ui,Segoe UI,sans-serif";
  const add = (css, text, cls) => {
    const d = document.createElement("div");
    d.style.cssText = "position:fixed;pointer-events:none;" + css;
    if (text !== undefined && text !== null) d.textContent = text;
    if (cls) d.className = cls;
    host.appendChild(d);
    return d;
  };
  const rectOf = (i) => {
    const el = (window.__healwright_candidates || [])[i];
    if (!el || !el.isConnected) return null;
    const r = el.getBoundingClientRect();
    return { x: r.left, y: r.top, w: r.width, h: r.height };
  };
  let banner = null, panel = null, cursor = null;
  const api = {
    mount() { if (!host.isConnected) (document.body || document.documentElement).appendChild(host); },
    hide() { host.style.display = "none"; },
    show() { host.style.display = ""; },
    clear() {
      for (const n of Array.from(host.children)) if (n !== cursor) n.remove();
      banner = null; panel = null;
    },
    cursor(x, y, ms) {
      api.mount();
      if (!cursor) {
        cursor = add("left:0;top:0;width:28px;height:28px;transform-origin:4px 4px;" +
          "transition-property:transform;transition-timing-function:ease-in-out;" +
          "filter:drop-shadow(0 2px 3px rgba(0,0,0,.45))");
        cursor.innerHTML = '<svg width="28" height="28" viewBox="0 0 28 28"><path d="M4 3 L4 23 L9.5 18 ' +
          'L13 26 L16.5 24.5 L13 16.8 L20.5 16.8 Z" fill="#111" stroke="#fff" stroke-width="2"/></svg>';
        cursor.style.transitionDuration = "0ms";
        cursor.style.transform = `translate(${window.__hwCursorX || 40}px,${window.__hwCursorY || 40}px)`;
        void cursor.offsetWidth;
      }
      cursor.style.transitionDuration = `${ms}ms`;
      cursor.style.transform = `translate(${x}px,${y}px)`;
      window.__hwCursorX = x; window.__hwCursorY = y;
    },
    press() {
      if (!cursor) return;
      const base = `translate(${window.__hwCursorX}px,${window.__hwCursorY}px)`;
      cursor.style.transitionDuration = "120ms";
      cursor.style.transform = base + " scale(0.75)";
      setTimeout(() => { cursor.style.transform = base; }, 160);
    },
    banner(text, color) {
      api.mount();
      if (!banner) banner = add("left:50%;top:12px;transform:translateX(-50%);padding:10px 18px;" +
        "border-radius:10px;color:#fff;font-size:18px;box-shadow:0 6px 24px rgba(0,0,0,.35);max-width:80vw");
      banner.style.background = color;
      banner.textContent = text;
    },
    box(r, color, label, cls, dashed) {
      api.mount();
      add(`left:${r.x - 5}px;top:${r.y - 5}px;width:${r.w + 10}px;height:${r.h + 10}px;` +
        `border:4px ${dashed ? "dashed" : "solid"} ${color};border-radius:8px;` +
        `box-shadow:0 0 0 6px ${color}33`, null, cls);
      if (label) add(`left:${r.x - 5}px;top:${Math.max(r.y - 38, 0)}px;padding:5px 10px;border-radius:6px;` +
        `background:${color};color:#fff;white-space:nowrap`, label, cls);
    },
    unbox(cls) { for (const n of Array.from(host.querySelectorAll("." + cls))) n.remove(); },
    flash(r) {
      api.mount();
      const d = add(`left:${r.x - 8}px;top:${r.y - 8}px;width:${r.w + 16}px;height:${r.h + 16}px;` +
        "border-radius:10px;background:rgba(250,204,21,.85);transition:opacity 900ms ease-out", null, "hw-flash");
      requestAnimationFrame(() => requestAnimationFrame(() => { d.style.opacity = "0"; }));
    },
    failed(b, selector) {
      api.mount();
      add(`left:${b.x - 4}px;top:${b.y - 4}px;width:${b.w + 8}px;height:${b.h + 8}px;` +
        "border:3px dashed #e11d48;border-radius:6px;background:rgba(225,29,72,.10)");
      add(`left:${b.x - 4}px;top:${Math.max(b.y - 34, 0)}px;padding:4px 8px;border-radius:6px;` +
        "background:#e11d48;color:#fff;white-space:nowrap", `✗ old selector failed: ${selector}`);
    },
    badges(items) {
      api.mount();
      for (const it of items) {
        const r = rectOf(it.index);
        if (!r) continue;
        add(`left:${r.x - 3}px;top:${r.y - 3}px;width:${r.w + 6}px;height:${r.h + 6}px;` +
          "border:2px solid #f59e0b;border-radius:6px");
        add(`left:${r.x + r.w - 6}px;top:${Math.max(r.y - 14, 0)}px;padding:3px 8px;border-radius:999px;` +
          "background:#f59e0b;color:#111;white-space:nowrap", `#${it.rank}  ${it.score.toFixed(2)}`);
      }
    },
    spotlight(i) {
      const r = rectOf(i);
      if (r) api.box(r, "#f59e0b", null, "hw-spot");
    },
    tag(i, text, color) {
      api.mount();
      const r = rectOf(i);
      if (!r) return;
      add(`left:${r.x}px;top:${r.y + r.h + 8}px;padding:5px 10px;border-radius:8px;background:${color};` +
        "color:#fff;white-space:nowrap;box-shadow:0 4px 14px rgba(0,0,0,.3)", text);
    },
    cross(i) {
      api.mount();
      const r = rectOf(i);
      if (!r) return;
      add(`left:${r.x - 4}px;top:${r.y - 4}px;width:${r.w + 8}px;height:${r.h + 8}px;` +
        "border:3px solid #dc2626;border-radius:6px;background:rgba(220,38,38,.25)");
      const len = Math.hypot(r.w, r.h) + 8;
      const ang = Math.atan2(r.h, r.w) * 180 / Math.PI;
      for (const a of [ang, -ang]) {
        add(`left:${r.x + r.w / 2 - len / 2}px;top:${r.y + r.h / 2 - 2}px;width:${len}px;height:4px;` +
          `background:#dc2626;transform:rotate(${a}deg)`);
      }
    },
    ring(i) {
      api.mount();
      const r = rectOf(i);
      if (!r) return;
      add(`left:${r.x - 8}px;top:${r.y - 8}px;width:${r.w + 16}px;height:${r.h + 16}px;` +
        "border:4px solid #16a34a;border-radius:12px;box-shadow:0 0 0 6px rgba(22,163,74,.30)");
    },
    panel(lines, color) {
      api.mount();
      if (!panel) panel = add("right:16px;bottom:16px;width:440px;padding:12px 14px;border-radius:10px;" +
        "background:rgba(17,24,39,.94);color:#f9fafb;font:500 13px/1.45 ui-monospace,Consolas,monospace;" +
        "white-space:pre-wrap;box-shadow:0 8px 28px rgba(0,0,0,.4)");
      panel.style.borderLeft = `6px solid ${color}`;
      panel.textContent = lines.join("\n");
    },
  };
  window.__hwOverlay = api;
})()
"""


def call(page: Page, fn: str, *args: Any) -> Any:
    """Run one overlay function in the page (installs the overlay API first)."""
    page.evaluate(JS)
    return page.evaluate(f"(a) => window.__hwOverlay.{fn}(...a)", list(args))


class StageHandler(Protocol):
    def handle(self, stage: str, page: Page | None, data: dict[str, Any]) -> None: ...


active: StageHandler | None = None


def emit(stage: str, page: Page | None, **data: Any) -> None:
    """Report one backend event. No-op unless a handler is installed; never raises.
    ``page`` is None for events outside the test's page (e.g. the sandbox's replay)."""
    handler = active
    if handler is None:
        return
    try:
        if page is not None and page.is_closed():
            return
        handler.handle(stage, page, data)
    except Exception:  # an overlay must never change a heal's outcome
        log.debug("healwright: overlay stage %s failed", stage, exc_info=True)


__all__ = [
    "JS",
    "StageHandler",
    "active",
    "add_paused",
    "call",
    "emit",
    "paused_total",
    "work_clock",
]
