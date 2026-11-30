// HealWright live chaos injector. Runs ONLY inside our own browser (a Playwright init
// script), so the real site is never touched: it rewrites the local DOM copy.
//
// Called as  (cfg) => ...  with cfg = {selector, mutation, deferred}:
//   rename      the target keeps its place, but its id, test-id and classes change
//               (inline styles copied first, so it still LOOKS the same);
//   distractor  an inert, identical-looking clone takes the target's place (old id
//               plus "-v2"), and the real target is renamed and moved right after it;
//   regression  the target is removed.
// Every element that matches the selector is mutated once, also after client-side
// navigation (a MutationObserver), before Playwright can see it (observer callbacks
// run as microtasks, ahead of any Playwright evaluation task).
// deferred: nothing happens until window.__hwChaos.go() (the watch-mode director shows
// the original button first); once started, it stays on for this tab (sessionStorage).
(cfg) => {
  if (window.__hwChaos) return;
  const state = { mutation: cfg.mutation, selector: cfg.selector, applied: 0, renamedId: null };
  window.__hwChaos = state;
  const done = new WeakSet();
  const KEEP = [
    "display", "box-sizing", "width", "height", "padding", "margin", "border", "border-radius",
    "background", "background-color", "color", "font-family", "font-size", "font-weight",
    "line-height", "text-align", "text-transform", "letter-spacing", "cursor", "outline",
  ];
  const freezeStyle = (el) => {
    const cs = getComputedStyle(el);
    for (const p of KEEP) el.style.setProperty(p, cs.getPropertyValue(p));
  };
  const scrambleClasses = (el) => {
    const tokens = Array.from(el.classList);
    el.className = tokens.map((c, i) => `css-${(c.length * 7919 + i * 104729).toString(36)}`).join(" ");
  };
  const TEST_ATTRS = ["data-test", "data-testid", "data-test-id", "data-qa", "data-cy"];
  const renameTarget = (el) => {
    freezeStyle(el);
    const newId = "cta-7f3a";
    el.id = newId;
    for (const a of TEST_ATTRS) if (el.hasAttribute(a)) el.setAttribute(a, "cta-primary");
    if (el.hasAttribute("name")) el.setAttribute("name", "cta-primary");
    scrambleClasses(el);
    state.renamedId = newId;
  };
  const mutate = (el) => {
    done.add(el);
    if (cfg.mutation === "regression") {
      el.remove();
    } else if (cfg.mutation === "rename") {
      renameTarget(el);
    } else if (cfg.mutation === "distractor") {
      const clone = el.cloneNode(true); // no listeners, no framework props: it does nothing
      done.add(clone);
      if (clone.id) clone.id = `${clone.id}-v2`;
      for (const a of TEST_ATTRS) {
        if (clone.hasAttribute(a)) clone.setAttribute(a, `${clone.getAttribute(a)}-v2`);
      }
      if (clone.hasAttribute("name")) clone.setAttribute("name", `${clone.getAttribute("name")}-v2`);
      if (clone.tagName === "BUTTON" || clone.tagName === "INPUT") {
        clone.setAttribute("type", "button"); // never submits a form
        clone.setAttribute("form", "hw-chaos-none");
      }
      freezeStyle(el);
      el.parentNode.insertBefore(clone, el); // the look-alike now sits where the target was
      if (clone.matches(cfg.selector)) {
        // the old selector must not find the look-alike either (e.g. a class selector):
        // keep its look with inline styles, then give it its own class names
        freezeStyle(clone);
        clone.className = Array.from(clone.classList).map((c) => `${c}-v2`).join(" ");
      }
      renameTarget(el);
      clone.after(el); // the real target moves just below it, in the same container
    }
    state.applied += 1;
  };
  const sweep = () => {
    let found;
    try {
      found = document.querySelectorAll(cfg.selector);
    } catch (e) {
      return;
    }
    for (const el of found) if (!done.has(el)) mutate(el);
  };
  const start = () => {
    sweep();
    new MutationObserver(sweep).observe(document.documentElement, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["id", "class", "data-test", "data-testid"],
    });
  };
  let started = false;
  const begin = () => {
    if (started) return;
    started = true;
    if (document.documentElement) start();
    else document.addEventListener("readystatechange", start, { once: true });
  };
  const KEY = "__hwChaosStarted";
  state.go = () => {
    try { sessionStorage.setItem(KEY, "1"); } catch (e) { /* storage blocked: this page only */ }
    begin();
    return { applied: state.applied, renamedId: state.renamedId };
  };
  let resume = false;
  try { resume = sessionStorage.getItem(KEY) === "1"; } catch (e) { resume = false; }
  // Start only after the page's own start-up scripts (inline, deferred and DOMContentLoaded
  // handlers) have run: a site that attaches its click handler by looking the button up by
  // id must still get its handler, exactly as on a deployed site whose button was renamed.
  // Elements rendered later (single-page apps) are caught by the MutationObserver.
  const afterScripts = (fn) => {
    const later = () => setTimeout(fn, 0);
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", later, { once: true });
    else later();
  };
  if (!cfg.deferred || resume) afterScripts(begin);
}
