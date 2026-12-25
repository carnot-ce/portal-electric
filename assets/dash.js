/* Portal energètic — capa de compatibilitat dels panells per a GitHub Pages.
   Els panells es van escriure per a claude.ai i fan servir l'objecte `dash`
   (dash.data, dash.draw, dash.calc, dash.onData, dash.colors...).
   Aquest fitxer implementa aquestes funcions llegint fitxers JSON del repositori,
   de manera que les pàgines funcionen igual sense dependre de Claude.
   Les dades es llegeixen de la carpeta indicada a <meta name="dash-data"> (per defecte "data/"). */
(function () {
  "use strict";
  const base = (document.querySelector('meta[name="dash-data"]') || {}).content || "data/";
  const sources = new Map();   // id -> {status, data, columns, message, meta}
  const calcs = new Map();     // id -> {inputs, fn}
  const calcCache = new Map(); // id -> {key, value}
  const loaders = new Map();
  const draws = new Map();     // name -> fn | {mount, update, unmount}
  const mounted = new WeakMap();
  const onDataFns = [];
  let params = {};
  let started = false;
  let pending = 0;
  let mo = null;

  const N = 8;
  const colors = Array.from({ length: N }, (_, i) => `var(--dash-c${i + 1})`);

  function toRows(raw) {
    if (Array.isArray(raw)) return { data: raw, meta: null };
    if (raw && typeof raw === "object") {
      for (const k of ["rows", "data", "results"]) if (Array.isArray(raw[k])) return { data: raw[k], meta: raw.meta || null };
    }
    return { data: raw, meta: null };
  }
  function columnsOf(rows) {
    if (!Array.isArray(rows)) return [];
    const s = new Set();
    rows.slice(0, 50).forEach((r) => r && typeof r === "object" && Object.keys(r).forEach((k) => s.add(k)));
    return [...s];
  }

  function load(id) {
    if (sources.has(id)) return sources.get(id);
    const st = { status: "loading", data: [], columns: [], message: "", refreshing: false, truncated: false, meta: null };
    sources.set(id, st);
    pending++;
    fetch(base + id + ".json", { cache: "no-cache" })
      .then((r) => { if (!r.ok) throw new Error(r.status === 404 ? "missing" : "HTTP " + r.status); return r.json(); })
      .then((raw) => {
        let { data, meta } = toRows(raw);
        const ld = loaders.get(id);
        if (ld) { try { data = ld.fn(raw); } catch (e) { console.error(e); } }
        Object.assign(st, { status: "ok", data, meta, columns: columnsOf(data) });
      })
      .catch((e) => { Object.assign(st, { status: e.message === "missing" ? "missing" : "error", message: String(e.message || e) }); console.warn("dash: no s'ha pogut carregar", id, e); })
      .finally(() => { pending--; schedule(); });
    return st;
  }

  function calcValue(id) {
    const c = calcs.get(id);
    const ins = c.inputs.map((i) => data(i));
    const bad = ins.find((d) => d.status !== "ok");
    if (bad) return { status: bad.status === "missing" ? "error" : bad.status, data: null, columns: [], message: bad.message || "", refreshing: false, truncated: false, meta: null };
    const key = ins.map((d) => d.data);
    const prev = calcCache.get(id);
    if (prev && prev.key.length === key.length && prev.key.every((k, i) => k === key[i]) && !c.usesParams) return prev.value;
    let v;
    try {
      const out = c.fn(...ins.map((d) => d.data));
      v = { status: "ok", data: out, columns: columnsOf(out), message: "", refreshing: false, truncated: false, meta: null };
    } catch (e) {
      console.error("dash.calc " + id, e);
      v = { status: "error", data: null, columns: [], message: String(e), refreshing: false, truncated: false, meta: null };
    }
    calcCache.set(id, { key, value: v });
    return v;
  }

  function data(id) {
    if (calcs.has(id)) return calcValue(id);
    return load(id);
  }

  function isHidden(el) {
    for (let n = el; n && n !== document; n = n.parentNode) {
      if (n.nodeType === 1 && (n.hasAttribute("hidden") || n.tagName === "TEMPLATE")) return true;
    }
    return false;
  }
  function nested(el) { // a drawing inside another drawing is never called
    for (let n = el.parentElement; n; n = n.parentElement) if (n.hasAttribute && n.hasAttribute("data-draw")) return true;
    return false;
  }

  const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver((entries) => {
    let any = false;
    for (const e of entries) { const w = Math.round(e.contentRect.width); if (e.target.__dashW !== w) { e.target.__dashW = w; any = true; } }
    if (any) schedule();
  }) : null;

  function runDraw(name, el) {
    const d = draws.get(name);
    if (!d) return;
    try {
      if (typeof d === "function") d(el);
      else {
        let m = mounted.get(el);
        if (!m) { el.replaceChildren(); m = { made: d.mount ? d.mount(el) : undefined }; mounted.set(el, m); }
        if (d.update) d.update(el, m.made);
      }
    } catch (e) {
      console.error("dash.draw " + name, e);
      if (typeof d === "object" && d.unmount) { try { d.unmount(el, (mounted.get(el) || {}).made); } catch (_) {} }
      mounted.delete(el);
    }
    if (ro && !el.__dashObs) { el.__dashObs = true; el.__dashW = Math.round(el.getBoundingClientRect().width); ro.observe(el); }
  }

  function drawAll(only) {
    document.querySelectorAll("[data-draw]").forEach((el) => {
      const name = el.getAttribute("data-draw");
      if (only && name !== only) return;
      if (isHidden(el) || nested(el)) return;
      runDraw(name, el);
    });
  }

  let raf = 0;
  function schedule() {
    if (!started || raf) return;
    raf = requestAnimationFrame(() => {
      raf = 0;
      onDataFns.forEach((f) => { try { f(); } catch (e) { console.error(e); } });
      drawAll();
      if (pending === 0) clearSkeletons();
      if (mo) mo.takeRecords();
    });
  }

  function clearSkeletons() {
    document.querySelectorAll(".dash-skeleton").forEach((el) => {
      const srcs = (el.getAttribute("data-source") || "").split(/\s+/).filter(Boolean);
      if (srcs.some((s) => (sources.get(s) || {}).status === "loading")) return;
      el.classList.remove("dash-skeleton");
      if (!el.textContent.trim() && !el.children.length) el.textContent = "—";
    });
  }

  function draw(name, impl) {
    if (impl === undefined) { if (started) drawAll(name); return; }
    draws.set(name, impl);
    if (started) drawAll(name);
  }

  const dash = {
    colors,
    data,
    draw,
    onData(fn) { onDataFns.push(fn); if (started) { try { fn(); } catch (e) { console.error(e); } } },
    calc(id, spec) {
      const src = String(spec.fn);
      calcs.set(id, { inputs: spec.inputs || [], fn: spec.fn, usesParams: /dash\.params\(/.test(src) });
    },
    loader(id, spec) { loaders.set(id, spec); },
    refresh(id) { if (sources.has(id)) { sources.delete(id); calcCache.clear(); load(id); } },
    params() { return Object.assign({}, params); },
    setParams(p) { for (const k in p) { if (p[k] === null || p[k] === undefined) delete params[k]; else params[k] = p[k]; } calcCache.clear(); schedule(); },
    resetParams() { params = {}; calcCache.clear(); schedule(); },
    setLink(name) { try { history.replaceState(null, "", name ? "#" + name : location.pathname + location.search); } catch (_) {} },
  };
  window.dash = dash;

  // Els panells pregunten de vegades per `claude.use(...)`: aquí no hi ha cap capacitat de claude.ai.
  if (!window.claude) window.claude = { use: async () => null };

  function start() {
    started = true;
    // Redibuixa quan una secció amagada es mostra
    const inDraw = (n) => { for (let x = n.nodeType === 1 ? n : n.parentElement; x; x = x.parentElement) if (x.hasAttribute("data-draw")) return true; return false; };
    mo = new MutationObserver((ms) => {
      if (ms.some((m) => !inDraw(m.target) && (m.type === "attributes" || [...m.addedNodes].some((a) => a.nodeType === 1)))) schedule();
    });
    mo.observe(document.body, { attributes: true, attributeFilter: ["hidden", "open"], subtree: true, childList: true });
    addEventListener("resize", schedule);
    onDataFns.forEach((f) => { try { f(); } catch (e) { console.error(e); } });
    drawAll();
    if (pending === 0) clearSkeletons();
    mo.takeRecords();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else queueMicrotask(start);
})();
