// memebot dashboard (Ideas #305). Read-only: it fetches the bot's data and draws it. Coin names come from strangers
// on pump.fun, so nothing from the data is ever inserted as HTML: every string goes in through textContent /
// createTextNode. Design brief: docs/DASHBOARD_DESIGN.md.
"use strict";

const SUMMARY_MS = 30000;
const INSIGHTS_MS = 60000;
const TRADES_MS = 10000;
const SVGNS = "http://www.w3.org/2000/svg";
const MINT_RE = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const MINUS = "−";
const PREFS_KEY = "memebot.dashboard.prefs";

let live = null, summary = null, insights = null, tradeList = null, botConfig = null;
let offset = 0;            // server clock minus this browser's clock, seconds
let liveFails = 0;
let tab = "live";
const hover = {};          // chart key -> last pointer x (kept across redraws)
const filters = { kind: "all", period: "7", q: "" };

// ---- preferences (this browser only) -------------------------------------------------------------------------------

const DEFAULTS = { tz: "local", clock: "auto", theme: "auto", refresh: "2", usd: "0", sound: "0" };
let prefs = { ...DEFAULTS };
try { prefs = { ...DEFAULTS, ...(JSON.parse(localStorage.getItem(PREFS_KEY) || "{}") || {}) }; } catch (e) { /* defaults */ }
function savePrefs() { try { localStorage.setItem(PREFS_KEY, JSON.stringify(prefs)); } catch (e) { /* not saved */ } }
function applyTheme() {
  if (prefs.theme === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = prefs.theme;
}
applyTheme();

// ---- small helpers -------------------------------------------------------------------------------------------------

function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") e.className = v;
    else e.setAttribute(k, v === true ? "" : String(v));
  }
  for (const k of kids.flat()) {
    if (k == null || k === false) continue;
    e.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
  return e;
}
function s(tag, attrs, text) {
  const e = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs || {})) if (v != null) e.setAttribute(k, String(v));
  if (text != null) e.textContent = String(text);
  return e;
}
const $ = (id) => document.getElementById(id);
const now = () => Date.now() / 1000 + offset;
const fin = (x) => typeof x === "number" && isFinite(x);

function fixed(x, d) { return fin(x) ? Math.abs(x).toFixed(d) : "–"; }
function signed(x, d, unit) {
  if (!fin(x)) return "–";
  const sign = x > 0 ? "+" : x < 0 ? MINUS : "";
  return sign + Math.abs(x).toFixed(d) + (unit || "");
}
function usd(sol) {
  return prefs.usd === "1" && live && fin(live.sol_usd) && fin(sol) ? " (US$" + (Math.abs(sol) * live.sol_usd).toFixed(2) + ")" : "";
}
// a signed number with its direction shown three ways: sign, arrow and colour (never colour alone)
function delta(x, d, unit, big) {
  if (!fin(x)) return h("span", { class: "muted" }, "–");
  const cls = x > 0 ? "up" : x < 0 ? "down" : "soft";
  const arrow = x > 0 ? "▲ " : x < 0 ? "▼ " : "";
  return h("span", { class: cls + (big ? "" : " num") }, arrow + signed(x, d, unit));
}
function dur(sec) {
  if (!fin(sec)) return "–";
  sec = Math.max(0, Math.round(sec));
  if (sec < 60) return sec + " s";
  if (sec < 3600) return Math.floor(sec / 60) + ":" + String(sec % 60).padStart(2, "0");
  const hrs = Math.floor(sec / 3600);
  if (hrs < 48) return hrs + " h " + Math.floor((sec % 3600) / 60) + " m";
  return Math.floor(hrs / 24) + " days";
}

// times in the viewer's own time zone (or UTC), 12- or 24-hour as chosen
function tzOpt() { return prefs.tz === "UTC" ? { timeZone: "UTC" } : {}; }
function clockOpt() { return prefs.clock === "auto" ? {} : { hour12: prefs.clock === "12" }; }
function fmtTime(ts, sec) {
  return new Date(ts * 1000).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit",
    ...(sec ? { second: "2-digit" } : {}), ...tzOpt(), ...clockOpt() });
}
function fmtDay(ts) {
  return new Date(ts * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric", ...tzOpt() });
}
function dayKey(ts) {   // YYYY-MM-DD in the chosen time zone
  const p = new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit", ...tzOpt() })
    .formatToParts(new Date(ts * 1000));
  const get = (t) => (p.find((x) => x.type === t) || {}).value;
  return `${get("year")}-${get("month")}-${get("day")}`;
}
function hourOf(ts) {
  return Number(new Intl.DateTimeFormat("en-GB", { hour: "2-digit", hourCycle: "h23", ...tzOpt() }).format(new Date(ts * 1000))) % 24;
}
function tzName() {
  if (prefs.tz === "UTC") return "UTC";
  const p = new Intl.DateTimeFormat(undefined, { timeZoneName: "short" }).formatToParts(new Date());
  return (p.find((x) => x.type === "timeZoneName") || {}).value || "local";
}
function sameDay(a, b) { return dayKey(a) === dayKey(b); }

function links(mint) {
  if (!MINT_RE.test(mint || "")) return [];
  const a = (href, text) => h("a", { href, target: "_blank", rel: "noopener noreferrer" }, text);
  return [a("https://pump.fun/coin/" + mint, "pump.fun"), a("https://dexscreener.com/solana/" + mint, "DexScreener"),
          a("https://solscan.io/token/" + mint, "Solscan")];
}
function niceTicks(lo, hi, n) {
  const span = hi - lo;
  if (!(span > 0)) return [lo];
  const raw = span / Math.max(1, n);
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((x) => x >= raw) || raw;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}
function exitName(kind) {
  return { "time stop": "2 h time stop", "hybrid": "30 s check", "300 s sale": "300 s sale", "dead coin": "dead coin",
           "agent-timed": "agent-timed sale", "buyback done": "after the buyback", "other": "other" }[kind] || kind;
}

// ---- hover readout shared by every chart ---------------------------------------------------------------------------

function attachHover(box, key, svg, plot, pick) {
  const tip = h("div", { class: "tip", hidden: true });
  box.append(tip);
  const cross = s("line", { class: "cross", y1: plot.t, y2: plot.t + plot.h, visibility: "hidden" });
  const dot = s("circle", { class: "dot", r: 4, visibility: "hidden" });
  svg.append(cross, dot);
  const hide = () => {
    delete hover[key];
    cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); tip.hidden = true;
  };
  const show = (px) => {
    const p = pick(px);
    if (!p) return hide();
    hover[key] = px;
    cross.setAttribute("x1", p.x); cross.setAttribute("x2", p.x); cross.setAttribute("visibility", "visible");
    if (p.y != null) { dot.setAttribute("cx", p.x); dot.setAttribute("cy", p.y); dot.setAttribute("visibility", "visible"); }
    else dot.setAttribute("visibility", "hidden");
    tip.replaceChildren(document.createTextNode(p.text[0]), h("span", { class: "muted" }, p.text[1] || ""));
    tip.hidden = false;
    const w = tip.offsetWidth, bw = box.clientWidth;
    let left = p.x + 10;
    if (left + w > bw) left = Math.max(0, p.x - w - 10);
    tip.style.left = left + "px";
    tip.style.top = Math.max(0, (p.y != null ? p.y : plot.t) - 30) + "px";
  };
  const local = (ev) => ev.clientX - svg.getBoundingClientRect().left;
  svg.addEventListener("pointermove", (ev) => show(local(ev)));
  svg.addEventListener("pointerleave", hide);
  box.addEventListener("keydown", (ev) => {
    if (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight") return;
    const step = plot.w / 40 * (ev.key === "ArrowLeft" ? -1 : 1);
    show(Math.min(plot.l + plot.w, Math.max(plot.l, (hover[key] != null ? hover[key] : plot.l + plot.w) + step)));
    ev.preventDefault();
  });
  box.addEventListener("blur", hide);
  if (hover[key] != null) show(hover[key]);
}

// ---- the price chart of one trade (a live lane, or the popup of a closed one) ----------------------------------------

function priceChart(box, t, dom, o) {
  // t: opened_at, ticks [[s since buy, SOL]], entry_px, graduated_at, hybrid_at, sale_at, (closed_at, exit_px)
  const G = live.grad_price_sol;
  const W = Math.max(280, o.width || box.clientWidth || 600), H = o.height || 138;
  const P = { l: 46, r: 74, t: t.graduated_at != null ? 34 : 14, b: 20 };   // room above the plot for event labels
  const plot = { l: P.l, t: P.t, w: W - P.l - P.r, h: H - P.t - P.b };
  const X = (sec) => plot.l + (sec / dom.xmax) * plot.w;
  const Y = (x) => plot.t + plot.h - ((Math.min(Math.max(x, dom.ylo), dom.yhi) - dom.ylo) / (dom.yhi - dom.ylo)) * plot.h;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img",
                         "aria-label": `${t.symbol}: price as a multiple of the graduation price since our buy` });
  const ex = t.entry_px ? t.entry_px / G : null;
  const nearBuy = (v) => ex != null && Math.abs(Y(v) - Y(ex)) < 11;
  const hybridOn = t.hybrid_at != null;
  for (const v of niceTicks(dom.ylo, dom.yhi, 4)) {
    if (Math.abs(v - 1) < 1e-9 || (hybridOn && Math.abs(v - live.hold_x) < 1e-9) || nearBuy(v)) continue;
    svg.append(s("line", { class: "grid", x1: plot.l, x2: plot.l + plot.w, y1: Y(v), y2: Y(v) }));
    svg.append(s("text", { x: plot.l - 6, y: Y(v) + 4, "text-anchor": "end" }, v.toFixed(2) + "x"));
  }
  const ref = (v, label) => {
    svg.append(s("line", { class: "ref", x1: plot.l, x2: plot.l + plot.w, y1: Y(v), y2: Y(v) }));
    if (!nearBuy(v)) svg.append(s("text", { x: plot.l - 6, y: Y(v) + 4, "text-anchor": "end" }, v.toFixed(2) + "x"));
    svg.append(s("text", { x: plot.l + plot.w, y: Y(v) - 4, "text-anchor": "end" }, label));
  };
  ref(1, "graduation price");
  if (hybridOn) ref(live.hold_x, "hold bar at the 30 s check");
  const xstep = dom.xmax > 1800 ? 600 : dom.xmax > 900 ? 300 : dom.xmax > 480 ? 120 : 60;
  svg.append(s("line", { class: "axis", x1: plot.l, x2: plot.l + plot.w, y1: plot.t + plot.h, y2: plot.t + plot.h }));
  for (let v = 0; v <= dom.xmax; v += xstep) {
    svg.append(s("text", { x: X(v), y: H - 5, "text-anchor": v === 0 ? "start" : "middle" }, v === 0 ? "buy" : dur(v)));
  }
  const events = [];
  if (t.graduated_at != null) events.push([t.graduated_at, "graduated"]);
  if (t.hybrid_at != null) events.push([t.hybrid_at, "30 s check"]);
  if (t.sale_at != null && (t.closed_at == null || t.sale_at <= t.closed_at + 1)) events.push([t.sale_at, "300 s sale"]);
  let row = 0, lastX = -1e9;
  const tnow = o.now;
  for (const [ts, label] of events) {
    const x = X(ts - t.opened_at);
    if (x < plot.l || x > plot.l + plot.w) continue;
    row = x - lastX < 70 ? 1 - row : 0;
    lastX = x;
    svg.append(s("line", { class: ts > tnow ? "future" : "event", x1: x, x2: x, y1: plot.t - 18 + row * 12, y2: plot.t + plot.h }));
    svg.append(s("text", { x: x + 3, y: plot.t - 22 + row * 12, class: ts > tnow ? "" : "ink2" }, label));
  }
  if (ex != null) {
    svg.append(s("line", { class: "event", x1: plot.l, x2: plot.l + plot.w, y1: Y(ex), y2: Y(ex), opacity: 0.8 }));
    svg.append(s("text", { x: plot.l - 6, y: Y(ex) + 4, "text-anchor": "end", class: "ink" }, ex.toFixed(2) + "x"));
    svg.append(s("text", { x: plot.l + plot.w, y: Y(ex) + (Y(ex) > plot.t + 14 ? -4 : 13), "text-anchor": "end", class: "ink2" }, "our buy"));
  }
  const pts = (t.ticks || []).map((k) => [X(k[0]), Y(k[1] / G), k]);
  if (pts.length > 1) svg.append(s("path", { class: "price", d: "M" + pts.map((q) => q[0].toFixed(1) + "," + q[1].toFixed(1)).join("L") }));
  if (ex != null) {
    const bx = X(0), by = Y(ex);
    svg.append(s("path", { class: "buy", d: `M${bx - 5},${by + 6}L${bx + 5},${by + 6}L${bx},${by - 3}Z` }));
  }
  if (pts.length) {
    const [lx, ly, k] = pts[pts.length - 1];
    const x = k[1] / G;
    const pct = t.entry_px ? (k[1] / t.entry_px - 1) * 100 : null;
    if (o.closed) {
      svg.append(s("circle", { class: "sold", cx: lx, cy: ly, r: 5 }));
      svg.append(s("text", { x: plot.l + plot.w + 8, y: ly - 1, class: "ink" }, "sold " + x.toFixed(2) + "x"));
    } else {
      svg.append(s("circle", { class: "dot", cx: lx, cy: ly, r: 4 }));
      svg.append(s("text", { x: plot.l + plot.w + 8, y: ly - 1, class: "ink" }, x.toFixed(2) + "x"));
    }
    // a live lane shows the price move since the buy; a closed trade's result (after costs) is in its header
    if (pct != null && !o.closed) svg.append(s("text", { x: plot.l + plot.w + 8, y: ly + 13, class: pct >= 0 ? "up" : "down" }, signed(pct, 1, "%")));
  }
  svg.append(s("rect", { class: "hit", x: plot.l, y: 0, width: plot.w, height: H }));
  box.replaceChildren(svg);
  if (o.key) {
    attachHover(box, o.key, svg, plot, (px) => {
      if (!pts.length) return null;
      let best = pts[0];
      for (const q of pts) if (Math.abs(q[0] - px) < Math.abs(best[0] - px)) best = q;
      const x = best[2][1] / G;
      const vs = t.entry_px ? (best[2][1] / t.entry_px - 1) * 100 : null;
      return { x: best[0], y: best[1], text: [x.toFixed(3) + "x graduation price",
               dur(best[2][0]) + " after the buy" + (vs != null ? ", " + signed(vs, 1, "%") + " vs our buy" : "")] };
    });
  }
}

function domainFor(list, tnow) {
  const G = live.grad_price_sol;
  let xmax = 360, ylo = 1, yhi = 1;
  for (const p of list) {
    const end = p.closed_at != null ? p.closed_at : tnow;
    xmax = Math.max(xmax, end - p.opened_at + 15);
    if (p.sale_at != null && p.closed_at == null) xmax = Math.max(xmax, p.sale_at - p.opened_at + 25);
    const ys = (p.ticks || []).map((k) => k[1] / G);
    if (p.entry_px) ys.push(p.entry_px / G);
    if (p.hybrid_at != null) ys.push(live.hold_x);
    for (const y of ys) if (fin(y)) { ylo = Math.min(ylo, y); yhi = Math.max(yhi, y); }
  }
  const pad = Math.max(0.03, (yhi - ylo) * 0.08);
  return { xmax, ylo: Math.max(0, ylo - pad), yhi: Math.min(yhi + pad, 3.2) };
}

// ---- the status line ---------------------------------------------------------------------------------------------

function renderBar() {
  const L = live;
  const kids = [h("span", { class: "name" }, "memebot")];
  const mode = String(L.mode || "paper").toUpperCase();
  kids.push(h("span", { class: "tag" + (mode === "LIVE" ? " live" : "") }, mode));
  if (L.demo) kids.push(h("span", { class: "tag demo" }, "DEMO DATA"));
  const seen = L.bot_seen_at;
  if (seen && now() - seen < 150) {
    kids.push(h("span", { class: "item soft" }, "bot running, last update ", h("span", { "data-since": seen }, dur(now() - seen)), " ago"));
  } else {
    kids.push(h("span", { class: "item notice" }, "⚠ bot not seen " + (seen ? "for " + dur(now() - seen) : "yet")));
  }
  if (L.kill_switch) kids.push(h("span", { class: "item notice crit" }, "⚠ kill switch: " + (L.kill_reason || "on")));
  if (L.halt_reason) kids.push(h("span", { class: "item notice" }, "⚠ paused: " + L.halt_reason));
  if (L.manual_pause) kids.push(h("span", { class: "item notice" }, "⚠ paused by hand"));
  if (L.paused && L.paused.length) kids.push(h("span", { class: "item notice" }, "⚠ paused: " + L.paused.join(", ")));
  if (liveFails > 1) kids.push(h("span", { class: "item notice crit" }, "⚠ can't reach the dashboard server"));
  kids.push(h("span", { class: "spacer" }));
  kids.push(h("span", { class: "item" }, "Equity ", h("b", { class: "num" }, fixed(L.equity_sol, 4)), " SOL", usd(L.equity_sol)));
  const t = L.today || {};
  kids.push(h("span", { class: "item" }, "Today ", delta(t.pnl_sol, 4, " SOL"),
              h("span", { class: "muted" }, " · " + t.trades + " trade" + (t.trades === 1 ? "" : "s") + ", " + t.won + " won")));
  kids.push(h("span", { class: "item muted num", "data-clock": "1" }, fmtTime(now(), true) + " " + tzName()));
  $("bar").replaceChildren(...kids);
}

// ---- Live -----------------------------------------------------------------------------------------------------------

function nextStep(p, t) {
  const out = [];
  if (p.graduated_at == null) {
    out.push(h("span", { class: "next" }, "on the bonding curve, waiting for it to graduate"));
  } else if (p.hybrid_at != null && t < p.hybrid_at && !p.hybrid_held && !p.hybrid_sell) {
    out.push(h("span", { class: "next" }, "30 s check in ", h("b", { "data-until": p.hybrid_at }, dur(p.hybrid_at - t)),
               " (sells under " + live.hold_x.toFixed(1) + "x the graduation price)"));
  } else if (p.hybrid_sell) {
    out.push(h("span", { class: "next" }, h("b", {}, "selling"), ": under " + live.hold_x.toFixed(1) + "x at the 30 s check"));
  } else if (p.sale_at != null && t < p.sale_at) {
    out.push(h("span", { class: "next" }, "sells into the buyback in ", h("b", { "data-until": p.sale_at }, dur(p.sale_at - t)),
               p.hybrid_held ? " (held at the 30 s check: " + live.hold_x.toFixed(1) + "x or more)" : ""));
  } else if (p.sale_at != null) {
    out.push(h("span", { class: "next" }, h("b", {}, "selling"), ": its sale time has passed"));
  }
  if (p.failed_sells > 0) out.push(h("span", { class: "notice" }, "⚠ " + p.failed_sells + " failed sale" + (p.failed_sells > 1 ? "s" : "") + " so far"));
  return out;
}

function renderLanes() {
  const ps = live.positions || [];
  $("open-count").textContent = ps.length ? String(ps.length) : "";
  const box = $("lanes");
  if (!ps.length) {
    box.replaceChildren(h("div", { class: "empty" }, "No open positions right now.",
      h("span", { class: "muted" }, "Each coin our bot buys gets a lane here: its price since the buy, when it graduated, and when it sells.")));
    return;
  }
  const t = now();
  const dom = domainFor(ps, t);
  const lanes = ps.map((p) => {
    const chart = h("div", { class: "chart", tabindex: 0 });
    const stage = p.graduated_at != null ? [" · graduated ", h("span", { "data-since": p.graduated_at }, dur(t - p.graduated_at)), " ago"] : [];
    const lane = h("article", { class: "lane" },
      h("div", { class: "lane-head" }, h("span", { class: "sym" }, p.symbol),
        h("span", { class: "meta" }, p.strategy || "", " · bought " + fmtTime(p.opened_at) + " · held ",
          h("span", { "data-since": p.opened_at }, dur(t - p.opened_at)), stage),
        h("span", { class: "gain" }, delta(p.gain_pct, 1, "%", true))),
      h("div", { class: "lane-sub" }, nextStep(p, t), h("span", { class: "num" }, "in: " + fixed(p.entry_sol, 4) + " SOL" + usd(p.entry_sol)),
        h("span", { class: "links" }, links(p.mint))),
      chart);
    return [lane, chart, p];
  });
  box.replaceChildren(...lanes.map((x) => x[0]));
  for (const [, chart, p] of lanes) priceChart(chart, p, dom, { now: t, key: "lane:" + p.mint });
}

function renderToday() {
  const t = live.today || {};
  const rows = [h("dt", {}, "Result"), h("dd", {}, delta(t.pnl_sol, 4, " SOL"), usd(t.pnl_sol)),
                h("dt", {}, "Closed trades"), h("dd", { class: "num" }, String(t.trades || 0)),
                h("dt", {}, "Won"), h("dd", { class: "num" }, t.trades ? `${t.won} (${Math.round(t.won / t.trades * 100)}%)` : "–"),
                h("dt", {}, "Open now"), h("dd", { class: "num" }, String((live.positions || []).length))];
  $("today").replaceChildren(...rows);
}

function renderFeed() {
  const items = (live.feed || []).map((e) => h("li", { class: e.kind === "failed" || e.kind === "order_failed" ? "failed" : "" },
    h("span", { class: "t" }, (sameDay(e.ts, now()) ? "" : fmtDay(e.ts) + " ") + fmtTime(e.ts, true)),
    h("span", { class: "what" }, h("span", { class: "k" }, (e.kind || "").replace(/_/g, " ")),
      e.symbol ? h("b", {}, e.symbol) : null, h("span", { class: "x" }, e.text || ""))));
  $("feed").replaceChildren(...(items.length ? items : [h("li", { class: "muted" }, "Nothing yet.")]));
}

// ---- Trades ---------------------------------------------------------------------------------------------------------

function spark(c) {
  const box = h("div", { class: "chart" });
  const W = 140, H = 28;
  const ks = c.ticks || [];
  if (ks.length < 2) return box;
  const span = (c.closed_at - c.opened_at) || ks[ks.length - 1][0] || 1;
  const ys = ks.map((k) => k[1]);
  if (c.entry_px) ys.push(c.entry_px);
  const lo = Math.min(...ys), hi = Math.max(...ys);
  const X = (sec) => 4 + (sec / span) * (W - 10);
  const Y = (v) => H - 4 - ((v - lo) / ((hi - lo) || 1)) * (H - 8);
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "price while held, buy and sale marked" });
  if (c.entry_px) svg.append(s("line", { class: "grid", x1: 0, x2: W, y1: Y(c.entry_px), y2: Y(c.entry_px) }));
  svg.append(s("path", { class: "spark", d: "M" + ks.map((k) => X(k[0]).toFixed(1) + "," + Y(k[1]).toFixed(1)).join("L") }));
  if (c.entry_px) svg.append(s("circle", { class: "buy", cx: X(0), cy: Y(c.entry_px), r: 3 }));
  const last = ks[ks.length - 1];
  svg.append(s("circle", { class: "sold", cx: X(last[0]), cy: Y(last[1]), r: 3 }));
  box.append(svg);
  return box;
}
function shortReason(r) { return String(r || "").replace(/\s*\(\d+s after graduation[^)]*\)/, "").slice(0, 140); }

function filteredTrades() {
  const list = (tradeList || []);
  const t = now();
  const q = filters.q.trim().toLowerCase();
  return list.filter((c) => {
    if (filters.kind === "won" && !(c.pnl_sol > 0)) return false;
    if (filters.kind === "lost" && !(c.pnl_sol < 0)) return false;
    if (filters.kind === "timestop" && !/time stop/i.test(c.reason || "")) return false;
    if (filters.period !== "all") {
      const days = Number(filters.period);
      if (days === 1 ? !sameDay(c.closed_at, t) : t - c.closed_at > days * 86400) return false;
    }
    if (q && !String(c.symbol || "").toLowerCase().includes(q) && !String(c.mint || "").toLowerCase().startsWith(q)) return false;
    return true;
  });
}

function renderTrades() {
  const table = $("trades-table");
  if (!tradeList) { table.replaceChildren(h("tbody", {}, h("tr", {}, h("td", { class: "muted" }, "Loading…")))); return; }
  const cs = filteredTrades();
  const won = cs.filter((c) => c.pnl_sol > 0).length;
  const total = cs.reduce((a, c) => a + (c.pnl_sol || 0), 0);
  $("trades-summary").replaceChildren(document.createTextNode(cs.length + " trade" + (cs.length === 1 ? "" : "s") + ", " + won + " won" +
    (cs.length ? " (" + Math.round(won / cs.length * 100) + "%), " : ", ")), delta(total, 4, " SOL"), usd(total));
  if (!cs.length) { table.replaceChildren(h("tbody", {}, h("tr", {}, h("td", { class: "muted" }, "No trades match.")))); return; }
  const t = now();
  const head = h("thead", {}, h("tr", {}, h("th", {}, "Closed"), h("th", {}, "Coin"), h("th", { class: "r" }, "Result"),
    h("th", { class: "r" }, "SOL"), h("th", { class: "r held" }, "Held"), h("th", {}, "Price while held"), h("th", { class: "reason" }, "How it ended")));
  const rows = cs.map((c) => {
    const tr = h("tr", { class: c.unwatched ? "unwatched" : "", tabindex: 0 },
      h("td", { class: "num" }, (sameDay(c.closed_at, t) ? "" : fmtDay(c.closed_at) + " ") + fmtTime(c.closed_at)),
      h("td", {}, MINT_RE.test(c.mint || "") ? h("a", { href: "https://pump.fun/coin/" + c.mint, target: "_blank", rel: "noopener noreferrer" }, c.symbol) : c.symbol),
      h("td", { class: "r" }, delta(c.pnl_pct, 1, "%")),
      h("td", { class: "r num" }, signed(c.pnl_sol, 4)),
      h("td", { class: "r num held" }, dur(c.closed_at - c.opened_at)),
      h("td", {}, spark(c)),
      h("td", { class: "reason", title: c.reason }, (c.unwatched ? "(unwatched) " : "") + shortReason(c.reason)));
    if (c.id) bindPopup(tr, c);
    return tr;
  });
  table.replaceChildren(head, h("tbody", {}, rows));
}

// the popup chart of one closed trade: where we bought, where we sold
const popCache = new Map();
let popFor = null, popOpenedAt = 0;
function bindPopup(tr, c) {
  const open = (ev) => { tr.classList.add("row-hover"); showPopup(tr, c, ev); };
  const close = () => { tr.classList.remove("row-hover"); if (popFor === c.id) hidePopup(); };
  tr.addEventListener("mouseenter", open);
  tr.addEventListener("mouseleave", close);
  tr.addEventListener("focus", open);
  tr.addEventListener("blur", close);
  tr.addEventListener("click", (ev) => {   // a phone: tap opens, tap again closes
    if (ev.target.closest("a")) return;
    // a tap also fires the hover that opened it: only a second tap, a moment later, closes it
    if (popFor === c.id && !$("pop").hidden && Date.now() - popOpenedAt > 500) close(); else open(ev);
  });
}
function hidePopup() { popFor = null; $("pop").hidden = true; }
async function showPopup(tr, c, ev) {
  if (popFor !== c.id) popOpenedAt = Date.now();
  popFor = c.id;
  const pop = $("pop");
  place(pop, tr, ev);
  pop.replaceChildren(h("div", { class: "head" }, h("b", {}, c.symbol), h("span", { class: "muted" }, "loading…")));
  pop.hidden = false;
  let t = popCache.get(c.id);
  if (!t) {
    try { t = await getJSON("/api/trade?id=" + encodeURIComponent(c.id)); popCache.set(c.id, t); } catch (e) { t = null; }
  }
  if (popFor !== c.id) return;
  if (!t || !(t.ticks || []).length) {
    pop.replaceChildren(h("div", { class: "head" }, h("b", {}, c.symbol), h("span", { class: "r" }, delta(c.pnl_pct, 1, "%"))),
      h("div", { class: "sub" }, "No saved prices for this trade (the bot saves them from Oct 11 on)."));
    return;
  }
  const chart = h("div", { class: "chart" });
  pop.replaceChildren(
    h("div", { class: "head" }, h("b", {}, t.symbol), h("span", { class: "muted" }, "bought " + fmtTime(t.opened_at) + ", held " + dur(t.closed_at - t.opened_at)),
      h("span", { class: "r" }, delta(t.pnl_pct, 1, "%"), " ", h("span", { class: "num soft" }, signed(t.pnl_sol, 4, " SOL")))),
    h("div", { class: "sub" }, shortReason(t.reason)), chart);
  priceChart(chart, t, domainFor([t], t.closed_at), { now: t.closed_at, closed: true, width: 436, height: 180 });
  place(pop, tr, ev);
}
function place(pop, tr, ev) {
  if (window.innerWidth <= 640) { pop.style.top = ""; pop.style.left = ""; return; }
  const r = tr.getBoundingClientRect();
  const w = pop.offsetWidth || 460, hgt = pop.offsetHeight || 230;
  let left = (ev && ev.clientX ? ev.clientX : r.left + 200) + 18;
  if (left + w > window.innerWidth - 8) left = Math.max(8, left - w - 36);
  let top = r.bottom + 6;
  if (top + hgt > window.innerHeight - 8) top = Math.max(8, r.top - hgt - 6);
  pop.style.left = left + "px";
  pop.style.top = top + "px";
}

// ---- Results ------------------------------------------------------------------------------------------------------

function renderNumbers() {
  const S = summary, rows = [];
  const add = (label, value, note, extra) => {
    rows.push(h("dt", {}, label), h("dd", {}, value));
    if (extra) rows.push(h("dd", { class: "wide" }, extra));
    if (note) rows.push(h("dd", { class: "wide note" }, note));
  };
  const ss = S.since_start || {};
  const notes = [];
  if (ss.banked_sol) notes.push(fixed(ss.banked_sol, 4) + " SOL banked in the vault counted");
  const putIn = ss.topped_up_sol
    ? fixed(ss.put_in_sol, 4) + " SOL put in (" + fixed(ss.start_sol, 4) + " at the start + " + fixed(ss.topped_up_sol, 4) + " topped up)"
    : fixed(ss.start_sol, 4) + " SOL";
  add("Result since the start", delta(ss.made_pct, 1, "%"),
      signed(ss.made_sol, 4, " SOL") + usd(ss.made_sol) + " on " + putIn + (notes.length ? "; " + notes.join("; ") : ""));
  if (ss.last_topup_at != null) {
    add("Since the last top-up", delta(ss.since_topup_pct, 1, "%"),
        signed(ss.since_topup_sol, 4, " SOL") + usd(ss.since_topup_sol) + " on " + fixed(ss.last_topup_to_sol, 4) +
        " SOL, since " + fmtDay(ss.last_topup_at) + " " + fmtTime(ss.last_topup_at));
  }
  const b = S.boost || {};
  if (b.error) {
    add("BOOST numbers", h("span", { class: "muted" }, "not available"), b.error);
  } else {
    if (b.graduated != null) {
      const good = b.break_even != null && b.graduated >= b.break_even;
      const fill = h("div", { class: "fill " + (good ? "good" : "bad") });
      fill.style.width = (b.graduated * 100).toFixed(1) + "%";      // CSSOM, not a style attribute: the CSP blocks those
      const meter = h("div", { class: "meter", role: "img",
        "aria-label": `graduated ${Math.round(b.graduated * 100)}%, about ${Math.round((b.break_even || 0) * 100)}% needed` }, fill);
      if (b.break_even != null) {
        const mark = h("div", { class: "mark" });
        mark.style.left = `calc(${(b.break_even * 100).toFixed(1)}% - 1px)`;
        meter.append(mark);
      }
      add("Graduated after the buy, 7 days", h("span", { class: "num" }, Math.round(b.graduated * 100) + "% ±" + Math.round((b.graduated_se || 0) * 100)),
          (good ? "✓ above" : "✗ below") + " the ~" + Math.round((b.break_even || 0) * 100) + "% needed to break even" +
          (b.break_even_measured ? " (from these trades' own wins and losses)" : ""), meter);
    } else {
      add("Graduated after the buy, 7 days", h("span", { class: "muted" }, "no closed trades yet"));
    }
    add("Average shadow trade, 7 days", delta(b.avg_pct_7d, 1, "%"), (b.trades_7d || 0) + " trades as the rule buys them");
    add("Real-money check", h("span", {}, b.ready ? "✓ passes" : "not yet"), b.ready_why || "");
  }
  const at = S.all_time || {};
  add("Paper trades, all", h("span", { class: "num" }, (at.trades || 0) + ", " + (at.won || 0) + " won"), signed(at.pnl_sol, 4, " SOL") + usd(at.pnl_sol) + " in all");
  if (ss.vault_usd) add("Profit vault", h("span", { class: "num" }, "US$" + ss.vault_usd.toFixed(2)),
                        ss.pending_sol ? fixed(ss.pending_sol, 4) + " SOL waiting to be banked" : "banked as USDC");
  $("numbers").replaceChildren(...rows);
  $("size").replaceChildren(...(b.size_lines || []).map((line) => h("p", {}, line.trim())));
}

function equityChart() {
  const box = $("equity-chart");
  const pts = (summary.equity || []).filter((q) => fin(q[1]));
  if (pts.length < 2) { box.replaceChildren(h("div", { class: "muted" }, "Not enough equity history yet.")); return; }
  const W = Math.max(240, box.clientWidth || 340), H = 170;
  const P = { l: 44, r: 58, t: 8, b: 20 };
  const plot = { l: P.l, t: P.t, w: W - P.l - P.r, h: H - P.t - P.b };
  const t0 = pts[0][0], t1 = pts[pts.length - 1][0];
  const vs = pts.map((q) => q[1]);
  let lo = Math.min(...vs), hi = Math.max(...vs);
  const pad = Math.max((hi - lo) * 0.1, 0.005);
  lo -= pad; hi += pad;
  const X = (ts) => plot.l + ((ts - t0) / ((t1 - t0) || 1)) * plot.w;
  const Y = (v) => plot.t + plot.h - ((v - lo) / (hi - lo)) * plot.h;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": "Equity over time" });
  for (const v of niceTicks(lo, hi, 3)) {
    svg.append(s("line", { class: "grid", x1: plot.l, x2: plot.l + plot.w, y1: Y(v), y2: Y(v) }));
    svg.append(s("text", { x: plot.l - 6, y: Y(v) + 4, "text-anchor": "end" }, v.toFixed(v < 10 ? 2 : 1)));
  }
  svg.append(s("line", { class: "axis", x1: plot.l, x2: plot.l + plot.w, y1: plot.t + plot.h, y2: plot.t + plot.h }));
  const days = (t1 - t0) / 86400, every = days > 20 ? 7 : days > 8 ? 3 : 1;
  for (let d = Math.ceil(t0 / 86400) * 86400; d <= t1; d += 86400 * every) svg.append(s("text", { x: X(d), y: H - 5, "text-anchor": "middle" }, fmtDay(d)));
  const xy = pts.map((q) => [X(q[0]), Y(q[1]), q]);
  svg.append(s("path", { class: "price", d: "M" + xy.map((q) => q[0].toFixed(1) + "," + q[1].toFixed(1)).join("L") }));
  const [lx, ly, lq] = xy[xy.length - 1];
  svg.append(s("circle", { class: "dot", cx: lx, cy: ly, r: 4 }));
  svg.append(s("text", { x: lx + 8, y: ly + 4, class: "ink" }, lq[1].toFixed(4)));
  svg.append(s("rect", { class: "hit", x: plot.l, y: 0, width: plot.w, height: H }));
  box.replaceChildren(svg);
  attachHover(box, "equity", svg, plot, (px) => {
    let best = xy[0];
    for (const q of xy) if (Math.abs(q[0] - px) < Math.abs(best[0] - px)) best = q;
    return { x: best[0], y: best[1], text: [best[2][1].toFixed(4) + " SOL", fmtDay(best[2][0]) + " " + fmtTime(best[2][0])] };
  });
  const byDay = new Map();
  for (const q of pts) byDay.set(fmtDay(q[0]), q[1]);
  $("equity-table").replaceChildren(h("thead", {}, h("tr", {}, h("th", {}, "Day"), h("th", { class: "r" }, "Equity at the day's end, SOL"))),
    h("tbody", {}, [...byDay].reverse().map(([d, v]) => h("tr", {}, h("td", {}, d), h("td", { class: "r num" }, v.toFixed(4))))));
}

function barChart(box, key, items, o) {
  // items: [{label, value, note}], bars from zero, green above / red below (or the series blue with o.plain)
  if (!items.length) { box.replaceChildren(h("div", { class: "muted" }, o.empty || "Nothing yet.")); return; }
  const W = Math.max(240, box.clientWidth || 340), H = o.height || 140;
  const P = { l: 48, r: 8, t: 8, b: o.labelRows === 2 ? 30 : 20 };
  const plot = { l: P.l, t: P.t, w: W - P.l - P.r, h: H - P.t - P.b };
  const vals = items.map((d) => d.value || 0);
  let lo = Math.min(0, ...vals), hi = Math.max(0, ...vals, o.ref != null ? o.ref : 0);
  if (hi - lo < 1e-12) { lo = -1; hi = 1; }
  const pad = (hi - lo) * 0.08;
  lo -= lo < 0 ? pad : 0; hi += pad;
  const Y = (v) => plot.t + plot.h - ((v - lo) / (hi - lo)) * plot.h;
  const slot = plot.w / items.length, bw = Math.min(24, Math.max(4, slot - 6));
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": o.aria || "" });
  for (const v of niceTicks(lo, hi, 3)) {
    svg.append(s("line", { class: Math.abs(v) < 1e-12 ? "axis" : "grid", x1: plot.l, x2: plot.l + plot.w, y1: Y(v), y2: Y(v) }));
    svg.append(s("text", { x: plot.l - 6, y: Y(v) + 4, "text-anchor": "end" }, o.tick ? o.tick(v) : String(v)));
  }
  if (o.ref != null) {
    svg.append(s("line", { class: "ref", x1: plot.l, x2: plot.l + plot.w, y1: Y(o.ref), y2: Y(o.ref) }));
    svg.append(s("text", { x: plot.l + plot.w, y: Y(o.ref) - 4, "text-anchor": "end" }, o.refLabel || ""));
  }
  const zero = Y(Math.max(lo, 0));
  items.forEach((d, i) => {
    const cx = plot.l + slot * i + slot / 2, v = d.value || 0;
    if (Math.abs(Y(v) - zero) >= 1) {
      const top = Math.min(Y(v), zero), bot = Math.max(Y(v), zero), r = Math.min(4, (bot - top) / 2), x0 = cx - bw / 2, x1 = cx + bw / 2;
      const path = v >= 0
        ? `M${x0},${bot}L${x0},${top + r}Q${x0},${top} ${x0 + r},${top}L${x1 - r},${top}Q${x1},${top} ${x1},${top + r}L${x1},${bot}Z`
        : `M${x0},${top}L${x0},${bot - r}Q${x0},${bot} ${x0 + r},${bot}L${x1 - r},${bot}Q${x1},${bot} ${x1},${bot - r}L${x1},${top}Z`;
      svg.append(s("path", { class: o.plain ? "bar-plain" : v >= 0 ? "bar-up" : "bar-down", d: path }));
    }
    if (!o.everyOther || i % 2 === items.length % 2 || items.length <= 8) {
      svg.append(s("text", { x: cx, y: H - (o.labelRows === 2 ? 16 : 5), "text-anchor": "middle" }, d.label));
      if (o.labelRows === 2 && d.label2) svg.append(s("text", { x: cx, y: H - 4, "text-anchor": "middle" }, d.label2));
    }
  });
  svg.append(s("rect", { class: "hit", x: plot.l, y: 0, width: plot.w, height: H }));
  box.replaceChildren(svg);
  attachHover(box, key, svg, plot, (px) => {
    const i = Math.min(items.length - 1, Math.max(0, Math.floor((px - plot.l) / slot)));
    return { x: plot.l + slot * i + slot / 2, y: null, text: [items[i].tipMain, items[i].tipNote || ""] };
  });
}

function dailyChart() {
  const tnow = now();
  const keys = [];
  for (let k = 13; k >= 0; k--) keys.push(dayKey(tnow - k * 86400));
  const byDay = new Map(keys.map((k) => [k, { pnl: 0, n: 0 }]));
  for (const [ts, pnl] of summary.closed_15d || []) {
    const k = dayKey(ts);
    if (byDay.has(k)) { const d = byDay.get(k); d.pnl += pnl; d.n += 1; }
  }
  $("daily-tz").textContent = "SOL, days in " + tzName();
  const items = keys.map((k) => {
    const d = byDay.get(k);
    return { label: k.slice(8), value: d.pnl, tipMain: signed(d.pnl, 4, " SOL"), tipNote: k + ", " + d.n + " trade" + (d.n === 1 ? "" : "s") };
  });
  barChart($("daily-chart"), "daily", items, { aria: "Result by day", tick: (v) => Math.abs(v) < 1e-12 ? "0" : signed(v, 2), everyOther: true });
  $("daily-table").replaceChildren(h("thead", {}, h("tr", {}, h("th", {}, "Day"), h("th", { class: "r" }, "Trades"), h("th", { class: "r" }, "Result, SOL"))),
    h("tbody", {}, keys.slice().reverse().map((k) => h("tr", {}, h("td", {}, k), h("td", { class: "r num" }, byDay.get(k).n),
      h("td", { class: "r" }, delta(byDay.get(k).pnl, 4))))));
}

// ---- Insights -----------------------------------------------------------------------------------------------------

function renderInsights() {
  const I = insights;
  if (!I) { $("findings").replaceChildren(h("li", { class: "muted" }, "Working it out…")); return; }
  $("ins-span").textContent = "last " + I.days + " days, " + (I.rows || []).length + " closed trades";
  $("findings").replaceChildren(...(I.findings || []).map((f) => h("li", {}, f.text, f.weak ? h("span", { class: "weak" }, "(few trades: a hint, not proof)") : null)));
  const ex = (I.exits || []).map((e) => ({ label: exitName(e.kind), value: e.pnl_sol, tipMain: signed(e.pnl_sol, 4, " SOL"),
    tipNote: e.n + " trades, average " + signed(e.avg_pct, 1, "%") }));
  barChart($("exit-chart"), "exits", ex, { aria: "Result by exit type", tick: (v) => Math.abs(v) < 1e-12 ? "0" : signed(v, 2), empty: "No closed trades yet." });
  // by the hour of the buy, in the viewer's own time zone
  const hours = Array.from({ length: 24 }, () => []);
  for (const r of I.rows || []) if (fin(r[0])) hours[hourOf(r[0])].push(r[1]);
  $("hour-tz").textContent = "average result, hours in " + tzName();
  const hi = hours.map((v, i) => ({ label: String(i), value: v.length ? v.reduce((a, b) => a + b, 0) / v.length : 0,
    tipMain: v.length ? signed(v.reduce((a, b) => a + b, 0) / v.length, 1, "%") + " average" : "no trades",
    tipNote: i + ":00 to " + i + ":59, " + v.length + " trade" + (v.length === 1 ? "" : "s") }));
  barChart($("hour-chart"), "hours", hi, { aria: "Average result by hour", tick: (v) => signed(v, 0, "%"), everyOther: true });
  const weeks = (I.weeks || []).filter((w) => fin(w.graduated));
  barChart($("week-chart"), "weeks", weeks.map((w) => ({ label: "to " + fmtDay(w.end), value: w.graduated * 100,
    tipMain: Math.round(w.graduated * 100) + "% graduated", tipNote: w.n + " trades, average " + signed(w.avg_pct, 1, "%") })),
    { aria: "Graduation share by week", plain: true, tick: (v) => v.toFixed(0) + "%", ref: 85, refLabel: "~85% needed to break even",
      empty: "Not enough shadow trades yet.", height: 130 });
  const L = (I.losers || []).slice(-15);   // the 15 most recent
  $("losers").replaceChildren(...(L.length ? [h("thead", {}, h("tr", {}, h("th", {}, "Coin"), h("th", { class: "r" }, "Result"),
      h("th", { class: "r" }, "Highest after the buy"), h("th", { class: "r" }, "When"), h("th", { class: "r" }, "Held"), h("th", {}, "Graduated?"))),
    h("tbody", {}, L.slice().reverse().map((x) => h("tr", {}, h("td", {}, x.symbol), h("td", { class: "r" }, delta(x.pct, 0, "%")),
      h("td", { class: "r" }, delta(x.peak_pct, 1, "%")), h("td", { class: "r num" }, dur(x.peak_s) + " in"),
      h("td", { class: "r num" }, dur(x.held_s)), h("td", {}, x.graduated ? "yes" : "no"))))]
    : [h("tbody", {}, h("tr", {}, h("td", { class: "muted" }, "No big losers with saved prices yet (the bot saves prices from Oct 11 on).")))]));
  renderReview(I.review);
}

function renderReview(r) {
  const box = $("review");
  if (!r) {
    box.replaceChildren(h("p", {}, "No review yet. Once a night the bot can ask Claude to read the day's trades and write what worked, " +
      "what lost money and what it would change (nothing is changed for you). It needs an Anthropic API key in .env " +
      "(ANTHROPIC_API_KEY, about US$0.10-0.30 a night); the review then shows up here and in reports/."));
    return;
  }
  const list = (title, xs) => (xs && xs.length ? [h("h3", {}, title), h("ul", {}, xs.map((x) => h("li", {}, String(x))))] : []);
  const props = (r.proposals || []).map((p) => typeof p === "string" ? p :
    [p.setting, p.current != null ? "from " + p.current : "", p.proposed != null ? "to " + p.proposed : "", p.reason ? ": " + p.reason : ""].filter(Boolean).join(" "));
  box.replaceChildren(h("p", { class: "headline" }, r.headline || "Review"),
    h("p", { class: "muted small" }, "Written by Claude for " + (r.day || "the last day") + (r.verdict ? "; verdict: " + String(r.verdict).replace(/_/g, " ") : "")),
    ...list("What worked", r.what_worked), ...list("What lost money", r.what_lost_money), ...list("Filters", r.filter_analysis),
    ...list("What it would change (you decide)", props));
}

// ---- Settings -----------------------------------------------------------------------------------------------------

function renderSettings() {
  const form = $("prefs");
  for (const [k, v] of Object.entries(prefs)) if (form.elements[k]) form.elements[k].value = v;
  if (!botConfig) return;
  $("bot-settings").replaceChildren(h("thead", {}, h("tr", {}, h("th", {}, "Setting"), h("th", {}, "Now"), h("th", {}, "Key"))),
    h("tbody", {}, botConfig.settings.map((x) => h("tr", {}, h("td", {}, x.label, x.note ? h("div", { class: "muted small" }, x.note) : null),
      h("td", { class: "v" }, x.value), h("td", { class: "k" }, x.key)))));
  $("about").replaceChildren(h("dt", {}, "Code version"), h("dd", { class: "mono" }, botConfig.version || "unknown"),
    h("dt", {}, "Journal"), h("dd", { class: "wide note mono" }, botConfig.journal || ""),
    h("dt", {}, "Time zone shown"), h("dd", {}, tzName()));
}
$("prefs").addEventListener("change", (ev) => {
  const el = ev.target;
  if (!el.name) return;
  prefs[el.name] = el.value;
  savePrefs();
  applyTheme();
  if (el.name === "sound" && el.value === "1") beep("buy");
  renderAll();
});
$("sound-test").addEventListener("click", () => { beep("buy"); setTimeout(() => beep("win"), 450); setTimeout(() => beep("loss"), 900); });

// ---- sounds on a buy or a sale (off unless chosen) -------------------------------------------------------------------

let audio = null, lastTradeTs = null;
function beep(kind) {
  try {
    audio = audio || new (window.AudioContext || window.webkitAudioContext)();
    const notes = { buy: [523, 659], win: [659, 880], loss: [440, 330] }[kind] || [600];
    notes.forEach((f, i) => {
      const o = audio.createOscillator(), g = audio.createGain();
      o.type = "sine"; o.frequency.value = f;
      const t0 = audio.currentTime + i * 0.12;
      g.gain.setValueAtTime(0.0001, t0); g.gain.exponentialRampToValueAtTime(0.12, t0 + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.11);
      o.connect(g).connect(audio.destination); o.start(t0); o.stop(t0 + 0.12);
    });
  } catch (e) { /* no sound here */ }
}
function soundsFor(L) {
  const trades = (L.feed || []).filter((e) => e.kind === "buy" || e.kind === "sell");
  const newest = trades.length ? trades[0].ts : 0;
  if (lastTradeTs == null) { lastTradeTs = newest; return; }   // no sounds for history
  if (prefs.sound !== "1") { lastTradeTs = Math.max(lastTradeTs, newest); return; }
  for (const e of trades.filter((x) => x.ts > lastTradeTs).reverse()) {
    if (e.kind === "buy") beep("buy");
    else beep(/sold for/.test(e.text) && (L.closed || []).some((c) => c.mint === e.mint && c.pnl_sol < 0) ? "loss" : "win");
  }
  lastTradeTs = Math.max(lastTradeTs, newest);
}

// ---- tabs, polling, the 1 s clock -----------------------------------------------------------------------------------

function showTab(name) {
  tab = ["live", "trades", "results", "insights", "settings"].includes(name) ? name : "live";
  for (const v of document.querySelectorAll(".view")) v.hidden = v.id !== "view-" + tab;
  for (const a of document.querySelectorAll(".tabs a")) {
    if (a.dataset.tab === tab) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  hidePopup();
  if (tab === "trades" && !tradeList) pollTrades();
  if (tab === "insights" && !insights) pollInsights();
  if (tab === "settings" && !botConfig) loadConfig();
  renderAll();
}
window.addEventListener("hashchange", () => showTab(location.hash.slice(1)));

for (const group of document.querySelectorAll("#filters .group")) {
  group.addEventListener("click", (ev) => {
    const b = ev.target.closest("button");
    if (!b) return;
    filters[group.dataset.filter] = b.dataset.v;
    for (const x of group.querySelectorAll("button")) x.setAttribute("aria-pressed", String(x === b));
    renderTrades();
  });
}
$("trade-search").addEventListener("input", (ev) => { filters.q = ev.target.value; renderTrades(); });

async function getJSON(url) {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(url + ": HTTP " + r.status);
  return r.json();
}

function renderAll() {
  if (!live) return;
  renderBar();
  if (tab === "live") { renderLanes(); renderToday(); renderFeed(); }
  if (tab === "trades") renderTrades();
  if (tab === "results" && summary) { renderNumbers(); equityChart(); dailyChart(); }
  if (tab === "insights") renderInsights();
  if (tab === "settings") renderSettings();
}

async function pollLive() {
  try {
    live = await getJSON("/api/live");
    offset = live.now - Date.now() / 1000;
    liveFails = 0;
    $("page").classList.remove("stale");
    soundsFor(live);
    if (tab === "live" || tab === "settings") renderAll(); else renderBar();
  } catch (e) {
    liveFails += 1;
    if (liveFails > 1) { $("page").classList.add("stale"); if (live) renderBar(); }
  } finally {
    setTimeout(pollLive, Math.max(1, Number(prefs.refresh) || 2) * 1000);
  }
}
async function pollSummary() {
  try { summary = await getJSON("/api/summary"); if (tab === "results") renderAll(); }
  catch (e) { /* keeps the last numbers */ } finally { setTimeout(pollSummary, SUMMARY_MS); }
}
let insightsTimer = null;
async function pollInsights() {
  clearTimeout(insightsTimer);
  try { insights = await getJSON("/api/insights"); if (tab === "insights") renderAll(); }
  catch (e) { /* keeps the last */ } finally { insightsTimer = setTimeout(() => { if (tab === "insights") pollInsights(); else insights = null; }, INSIGHTS_MS); }
}
let tradesTimer = null;
async function pollTrades() {
  clearTimeout(tradesTimer);
  try { tradeList = (await getJSON("/api/trades?limit=500")).trades; if (tab === "trades") renderTrades(); }
  catch (e) { /* keeps the last */ } finally { tradesTimer = setTimeout(() => { if (tab === "trades") pollTrades(); else tradeList = null; }, TRADES_MS); }
}
async function loadConfig() {
  try { botConfig = await getJSON("/api/config"); if (tab === "settings") renderSettings(); } catch (e) { /* retry on the next visit */ }
}

function tick() {
  const t = now();
  for (const e of document.querySelectorAll("[data-since]")) e.textContent = dur(t - Number(e.dataset.since));
  for (const e of document.querySelectorAll("[data-until]")) e.textContent = dur(Number(e.dataset.until) - t);
  for (const e of document.querySelectorAll("[data-clock]")) e.textContent = fmtTime(t, true) + " " + tzName();
}

let resizeTimer = null;
window.addEventListener("resize", () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(renderAll, 150); });
document.addEventListener("click", (ev) => {   // a tap outside a trade row closes its popup (phones)
  if (!ev.target.closest("#trades-table") && !ev.target.closest("#pop")) hidePopup();
});

showTab(location.hash.slice(1) || "live");
pollLive();
pollSummary();
setInterval(tick, 1000);
