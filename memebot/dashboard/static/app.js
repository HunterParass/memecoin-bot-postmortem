// memebot dashboard (Ideas #305). Read-only: it fetches /api/live every 2 s and /api/summary every 30 s and draws
// them. Coin names come from strangers on pump.fun, so nothing from the data is ever inserted as HTML: every string
// goes in through textContent / createTextNode. Design brief: docs/DASHBOARD_DESIGN.md.
"use strict";

const LIVE_MS = 2000;
const SUMMARY_MS = 30000;
const SVGNS = "http://www.w3.org/2000/svg";
const MINT_RE = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const MINUS = "−";

let live = null;
let summary = null;
let offset = 0;            // server clock minus this browser's clock, seconds
let liveFails = 0;
const hover = {};          // chart key -> last pointer x (kept across the 2 s redraws)

// ---- small helpers -------------------------------------------------------------------------------------------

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
function utcTime(ts, withSeconds) {
  const iso = new Date(ts * 1000).toISOString();
  return iso.slice(11, withSeconds ? 19 : 16);
}
function utcDay(ts) {
  const d = new Date(ts * 1000);
  return d.toLocaleDateString("en-GB", { month: "short", day: "2-digit", timeZone: "UTC" });
}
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

// ---- hover readout shared by every chart -----------------------------------------------------------------------

function attachHover(box, key, svg, plot, pick, draw) {
  // pick(px) -> {x, y, text: [main, muted]} | null for the plot x px (relative to the svg)
  const tip = h("div", { class: "tip", hidden: true });
  box.append(tip);
  const cross = s("line", { class: "cross", y1: plot.t, y2: plot.t + plot.h, visibility: "hidden" });
  const dot = s("circle", { class: "dot", r: 4, visibility: "hidden" });
  svg.append(cross, dot);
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
    if (draw) draw(p);
  };
  const hide = () => {
    delete hover[key];
    cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); tip.hidden = true;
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

// ---- the status line -------------------------------------------------------------------------------------------

function renderBar() {
  const L = live;
  const bar = $("bar");
  const kids = [h("span", { class: "name" }, "memebot")];
  const mode = String(L.mode || "paper").toUpperCase();
  kids.push(h("span", { class: "tag" + (mode === "LIVE" ? " live" : "") }, mode));
  if (L.demo) kids.push(h("span", { class: "tag demo" }, "DEMO DATA"));
  const seen = L.bot_seen_at;
  if (seen && now() - seen < 150) {
    kids.push(h("span", { class: "item soft" }, "bot running, last update ",
                h("span", { "data-since": seen }, dur(now() - seen)), " ago"));
  } else {
    kids.push(h("span", { class: "item notice" }, "⚠ bot not seen " + (seen ? "for " + dur(now() - seen) : "yet")));
  }
  if (L.kill_switch) kids.push(h("span", { class: "item notice crit" }, "⚠ kill switch: " + (L.kill_reason || "on")));
  if (L.halt_reason) kids.push(h("span", { class: "item notice" }, "⚠ paused: " + L.halt_reason));
  if (L.manual_pause) kids.push(h("span", { class: "item notice" }, "⚠ paused by hand"));
  if (L.paused && L.paused.length) kids.push(h("span", { class: "item notice" }, "⚠ paused: " + L.paused.join(", ")));
  if (liveFails > 1) kids.push(h("span", { class: "item notice crit" }, "⚠ can't reach the dashboard server"));
  kids.push(h("span", { class: "spacer" }));
  kids.push(h("span", { class: "item" }, "Equity ", h("b", { class: "num" }, fixed(L.equity_sol, 4)), " SOL"));
  const t = L.today || {};
  kids.push(h("span", { class: "item" }, "Today ", delta(t.pnl_sol, 4, " SOL"),
              h("span", { class: "muted" }, " · " + t.trades + " trade" + (t.trades === 1 ? "" : "s") + ", " + t.won + " won")));
  kids.push(h("span", { class: "item muted num", "data-clock": "1" }, utcTime(now(), true) + " UTC"));
  bar.replaceChildren(...kids);
}

// ---- one lane per open coin ------------------------------------------------------------------------------------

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

function laneDomains(ps, t) {
  const G = live.grad_price_sol;
  let xmax = 360, ylo = 1, yhi = 1;
  for (const p of ps) {
    xmax = Math.max(xmax, t - p.opened_at + 15);
    if (p.sale_at != null) xmax = Math.max(xmax, p.sale_at - p.opened_at + 25);
    const ys = p.ticks.map((k) => k[1] / G);
    if (p.entry_px) ys.push(p.entry_px / G);
    if (p.hybrid_at != null) ys.push(live.hold_x);
    for (const y of ys) { if (fin(y)) { ylo = Math.min(ylo, y); yhi = Math.max(yhi, y); } }
  }
  const pad = Math.max(0.03, (yhi - ylo) * 0.08);
  return { xmax, ylo: Math.max(0, ylo - pad), yhi: Math.min(yhi + pad, 3.2) };
}

function laneChart(box, p, dom, t) {
  const G = live.grad_price_sol;
  const W = Math.max(280, box.clientWidth || 600), H = 138;
  const P = { l: 46, r: 74, t: 26, b: 20 };
  const plot = { l: P.l, t: P.t, w: W - P.l - P.r, h: H - P.t - P.b };
  const X = (sec) => plot.l + (sec / dom.xmax) * plot.w;
  const Y = (x) => plot.t + plot.h - ((Math.min(Math.max(x, dom.ylo), dom.yhi) - dom.ylo) / (dom.yhi - dom.ylo)) * plot.h;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img",
                         "aria-label": `${p.symbol}: price as a multiple of the graduation price since our buy` });
  const ex = p.entry_px ? p.entry_px / G : null;
  const nearBuy = (v) => ex != null && Math.abs(Y(v) - Y(ex)) < 11;
  for (const v of niceTicks(dom.ylo, dom.yhi, 4)) {
    if (Math.abs(v - 1) < 1e-9 || Math.abs(v - live.hold_x) < 1e-9 || nearBuy(v)) continue;
    svg.append(s("line", { class: "grid", x1: plot.l, x2: plot.l + plot.w, y1: Y(v), y2: Y(v) }));
    svg.append(s("text", { x: plot.l - 6, y: Y(v) + 4, "text-anchor": "end" }, v.toFixed(2) + "x"));
  }
  const ref = (v, label) => {
    svg.append(s("line", { class: "ref", x1: plot.l, x2: plot.l + plot.w, y1: Y(v), y2: Y(v) }));
    if (!nearBuy(v)) svg.append(s("text", { x: plot.l - 6, y: Y(v) + 4, "text-anchor": "end" }, v.toFixed(2) + "x"));
    svg.append(s("text", { x: plot.l + plot.w, y: Y(v) - 4, "text-anchor": "end" }, label));
  };
  ref(1, "graduation price");
  if (p.hybrid_at != null) ref(live.hold_x, "hold bar at the 30 s check");
  const xstep = dom.xmax > 900 ? 300 : dom.xmax > 480 ? 120 : 60;
  svg.append(s("line", { class: "axis", x1: plot.l, x2: plot.l + plot.w, y1: plot.t + plot.h, y2: plot.t + plot.h }));
  for (let v = 0; v <= dom.xmax; v += xstep) {
    svg.append(s("text", { x: X(v), y: H - 5, "text-anchor": v === 0 ? "start" : "middle" }, v === 0 ? "buy" : dur(v)));
  }
  // what happens when: graduation, the 30 s check, the sale (ahead of the line while still to come)
  const events = [];
  if (p.graduated_at != null) events.push([p.graduated_at, "graduated"]);
  if (p.hybrid_at != null) events.push([p.hybrid_at, "30 s check"]);
  if (p.sale_at != null) events.push([p.sale_at, "300 s sale"]);
  let row = 0, lastX = -1e9;
  for (const [ts, label] of events) {
    const x = X(ts - p.opened_at);
    if (x < plot.l || x > plot.l + plot.w) continue;
    row = x - lastX < 70 ? 1 - row : 0;
    lastX = x;
    svg.append(s("line", { class: ts > t ? "future" : "event", x1: x, x2: x, y1: plot.t - 2 + row * 12, y2: plot.t + plot.h }));
    svg.append(s("text", { x: x + 3, y: plot.t - 6 + row * 12, class: ts > t ? "" : "ink2" }, label));
  }
  // where we bought: a line across at our price (its value in the margin, in ink), and the buy marker
  if (ex != null) {
    svg.append(s("line", { class: "event", x1: plot.l, x2: plot.l + plot.w, y1: Y(ex), y2: Y(ex), opacity: 0.8 }));
    svg.append(s("text", { x: plot.l - 6, y: Y(ex) + 4, "text-anchor": "end", class: "ink" }, ex.toFixed(2) + "x"));
    svg.append(s("text", { x: plot.l + plot.w, y: Y(ex) + (Y(ex) > plot.t + 14 ? -4 : 13), "text-anchor": "end",
                           class: "ink2" }, "our buy"));
  }
  const pts = p.ticks.map((k) => [X(k[0]), Y(k[1] / G), k]);
  if (pts.length > 1) {
    svg.append(s("path", { class: "price", d: "M" + pts.map((q) => q[0].toFixed(1) + "," + q[1].toFixed(1)).join("L") }));
  }
  if (ex != null) {
    const bx = X(0), by = Y(ex);
    svg.append(s("path", { class: "buy", d: `M${bx - 5},${by + 6}L${bx + 5},${by + 6}L${bx},${by - 3}Z` }));
  }
  if (pts.length) {
    const [lx, ly, k] = pts[pts.length - 1];
    svg.append(s("circle", { class: "dot", cx: lx, cy: ly, r: 4 }));
    const x = k[1] / G;
    svg.append(s("text", { x: plot.l + plot.w + 8, y: ly - 1, class: "ink" }, x.toFixed(2) + "x"));
    if (p.gain_pct != null) {
      svg.append(s("text", { x: plot.l + plot.w + 8, y: ly + 13, class: p.gain_pct >= 0 ? "up" : "down" },
                   signed(p.gain_pct, 1, "%")));
    }
  }
  svg.append(s("rect", { class: "hit", x: plot.l, y: 0, width: plot.w, height: H }));
  box.replaceChildren(svg);
  attachHover(box, "lane:" + p.mint, svg, plot, (px) => {
    if (!pts.length) return null;
    let best = pts[0];
    for (const q of pts) if (Math.abs(q[0] - px) < Math.abs(best[0] - px)) best = q;
    const x = best[2][1] / G;
    const vs = p.entry_px ? (best[2][1] / p.entry_px - 1) * 100 : null;
    return { x: best[0], y: best[1], text: [x.toFixed(3) + "x graduation price",
             dur(best[2][0]) + " after the buy" + (vs != null ? ", " + signed(vs, 1, "%") + " vs our buy" : "")] };
  });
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
  const dom = laneDomains(ps, t);
  const lanes = ps.map((p) => {
    const chart = h("div", { class: "chart", tabindex: 0 });
    const stage = p.graduated_at != null
      ? [" · graduated ", h("span", { "data-since": p.graduated_at }, dur(t - p.graduated_at)), " ago"] : [];
    const lane = h("article", { class: "lane" },
      h("div", { class: "lane-head" },
        h("span", { class: "sym" }, p.symbol),
        h("span", { class: "meta" }, p.strategy || "", " · held ",
          h("span", { "data-since": p.opened_at }, dur(t - p.opened_at)), stage),
        h("span", { class: "gain" }, delta(p.gain_pct, 1, "%", true))),
      h("div", { class: "lane-sub" }, nextStep(p, t),
        h("span", { class: "num" }, "in: " + fixed(p.entry_sol, 4) + " SOL"),
        h("span", { class: "links" }, links(p.mint))),
      chart);
    return [lane, chart, p];
  });
  box.replaceChildren(...lanes.map((x) => x[0]));
  for (const [, chart, p] of lanes) laneChart(chart, p, dom, t);
}

// ---- closed trades -----------------------------------------------------------------------------------------------

function spark(c) {
  const box = h("div", { class: "chart" });
  const W = 120, H = 26, G = live.grad_price_sol;
  const ks = c.ticks || [];
  if (ks.length < 2) return box;
  const span = (c.closed_at - c.opened_at) || ks[ks.length - 1][0] || 1;
  const ys = ks.map((k) => k[1]);
  if (c.entry_px) ys.push(c.entry_px);
  const lo = Math.min(...ys), hi = Math.max(...ys);
  const X = (sec) => 3 + (sec / span) * (W - 8);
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

function shortReason(r) {
  return String(r || "").replace(/\s*\(\d+s after graduation[^)]*\)/, "").slice(0, 120);
}

function renderClosed() {
  const cs = live.closed || [];
  $("closed-count").textContent = cs.length ? "last " + cs.length : "";
  const table = $("closed");
  if (!cs.length) {
    table.replaceChildren(h("tbody", {}, h("tr", {}, h("td", { class: "muted" }, "No closed trades yet."))));
    return;
  }
  const today = Math.floor(now() / 86400);
  const head = h("thead", {}, h("tr", {}, h("th", {}, "Closed (UTC)"), h("th", {}, "Coin"), h("th", { class: "r" }, "Result"),
    h("th", { class: "r" }, "SOL"), h("th", { class: "r held" }, "Held"), h("th", {}, "Price while held"),
    h("th", { class: "reason" }, "How it ended")));
  const rows = cs.map((c) => h("tr", { class: c.unwatched ? "unwatched" : "" },
    h("td", { class: "num" }, (Math.floor(c.closed_at / 86400) === today ? "" : utcDay(c.closed_at) + " ") + utcTime(c.closed_at)),
    h("td", {}, MINT_RE.test(c.mint || "") ? h("a", { href: "https://pump.fun/coin/" + c.mint, target: "_blank",
      rel: "noopener noreferrer" }, c.symbol) : c.symbol),
    h("td", { class: "r" }, delta(c.pnl_pct, 1, "%")),
    h("td", { class: "r num" }, signed(c.pnl_sol, 4)),
    h("td", { class: "r num held" }, dur(c.closed_at - c.opened_at)),
    h("td", {}, spark(c)),
    h("td", { class: "reason", title: c.reason }, (c.unwatched ? "(unwatched) " : "") + shortReason(c.reason))));
  table.replaceChildren(head, h("tbody", {}, rows));
}

// ---- the activity feed -------------------------------------------------------------------------------------------

function renderFeed() {
  const items = (live.feed || []).map((e) => h("li", { class: e.kind === "failed" || e.kind === "order_failed" ? "failed" : "" },
    h("span", { class: "t" }, utcTime(e.ts, true)),
    h("span", { class: "what" }, h("span", { class: "k" }, (e.kind || "").replace(/_/g, " ")),
      e.symbol ? h("b", {}, e.symbol) : null, h("span", { class: "x" }, e.text || ""))));
  $("feed").replaceChildren(...(items.length ? items : [h("li", { class: "muted" }, "Nothing yet.")]));
}

// ---- the numbers that decide -------------------------------------------------------------------------------------

function renderNumbers() {
  const S = summary, dl = $("numbers");
  const rows = [];
  const add = (label, value, note, extra) => {
    rows.push(h("dt", {}, label), h("dd", {}, value));
    if (extra) rows.push(h("dd", { class: "wide" }, extra));
    if (note) rows.push(h("dd", { class: "wide note" }, note));
  };
  const ss = S.since_start || {};
  const notes = [];
  if (ss.banked_sol) notes.push(fixed(ss.banked_sol, 4) + " SOL banked in the vault counted");
  if (ss.topped_up_sol) notes.push(fixed(ss.topped_up_sol, 4) + " SOL of top-ups left out");
  add("Result since the start", delta(ss.made_pct, 1, "%"),
      signed(ss.made_sol, 4, " SOL") + " on " + fixed(ss.start_sol, 4) + " SOL" + (notes.length ? "; " + notes.join("; ") : ""));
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
      add("Graduated after the buy, 7 days",
          h("span", { class: "num" }, Math.round(b.graduated * 100) + "% ±" + Math.round((b.graduated_se || 0) * 100)),
          (good ? "✓ above" : "✗ below") + " the ~" + Math.round((b.break_even || 0) * 100) +
          "% needed to break even" + (b.break_even_measured ? " (from these trades' own wins and losses)" : ""), meter);
    } else {
      add("Graduated after the buy, 7 days", h("span", { class: "muted" }, "no closed trades yet"));
    }
    add("Average shadow trade, 7 days", delta(b.avg_pct_7d, 1, "%"), (b.trades_7d || 0) + " trades as the rule buys them");
    add("Real-money check", h("span", {}, b.ready ? "✓ passes" : "not yet"), b.ready_why || "");
  }
  const at = S.all_time || {};
  add("Paper trades, all", h("span", { class: "num" }, (at.trades || 0) + ", " + (at.won || 0) + " won"),
      signed(at.pnl_sol, 4, " SOL") + " in all");
  if (ss.vault_usd) add("Profit vault", h("span", { class: "num" }, "$" + ss.vault_usd.toFixed(2)),
                        ss.pending_sol ? fixed(ss.pending_sol, 4) + " SOL waiting to be banked" : "banked as USDC");
  dl.replaceChildren(...rows);
  const size = (b.size_lines || []).map((line) => h("p", {}, line.trim()));
  $("size").replaceChildren(...size);
}

// ---- equity and daily results ------------------------------------------------------------------------------------

function equityChart() {
  const box = $("equity-chart");
  const pts = (summary.equity || []).filter((q) => fin(q[1]));
  if (pts.length < 2) { box.replaceChildren(h("div", { class: "muted" }, "Not enough equity history yet.")); return; }
  const W = Math.max(240, box.clientWidth || 340), H = 150;
  const P = { l: 44, r: 54, t: 8, b: 20 };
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
  const days = (t1 - t0) / 86400;
  const every = days > 20 ? 7 : days > 8 ? 3 : 1;
  for (let d = Math.ceil(t0 / 86400) * 86400; d <= t1; d += 86400 * every) {
    svg.append(s("text", { x: X(d), y: H - 5, "text-anchor": "middle" }, utcDay(d)));
  }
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
    return { x: best[0], y: best[1], text: [best[2][1].toFixed(4) + " SOL", utcDay(best[2][0]) + " " + utcTime(best[2][0]) + " UTC"] };
  });
  // the table twin: the last value of each day
  const byDay = new Map();
  for (const q of pts) byDay.set(utcDay(q[0]), q[1]);
  $("equity-table").replaceChildren(
    h("thead", {}, h("tr", {}, h("th", {}, "Day (UTC)"), h("th", { class: "r" }, "Equity at day's end, SOL"))),
    h("tbody", {}, [...byDay].reverse().map(([d, v]) => h("tr", {}, h("td", {}, d), h("td", { class: "r num" }, v.toFixed(4))))));
}

function dailyChart() {
  const box = $("daily-chart");
  const ds = summary.daily || [];
  if (!ds.length) { box.replaceChildren(); return; }
  const W = Math.max(240, box.clientWidth || 340), H = 130;
  const P = { l: 44, r: 8, t: 8, b: 20 };
  const plot = { l: P.l, t: P.t, w: W - P.l - P.r, h: H - P.t - P.b };
  const vals = ds.map((d) => d.pnl_sol || 0);
  let lo = Math.min(0, ...vals), hi = Math.max(0, ...vals);
  if (hi - lo < 1e-9) { lo = -0.01; hi = 0.01; }
  const pad = (hi - lo) * 0.08;
  lo -= lo < 0 ? pad : 0; hi += hi > 0 ? pad : 0;
  const Y = (v) => plot.t + plot.h - ((v - lo) / (hi - lo)) * plot.h;
  const slot = plot.w / ds.length;
  const bw = Math.min(24, Math.max(4, slot - 6));
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": "Result by day" });
  for (const v of niceTicks(lo, hi, 3)) {
    svg.append(s("line", { class: v === 0 ? "axis" : "grid", x1: plot.l, x2: plot.l + plot.w, y1: Y(v), y2: Y(v) }));
    svg.append(s("text", { x: plot.l - 6, y: Y(v) + 4, "text-anchor": "end" }, signed(v, 2).replace("+0.00", "0").replace(MINUS + "0.00", "0")));
  }
  const zero = Y(0);
  ds.forEach((d, i) => {
    const cx = plot.l + slot * i + slot / 2;
    const v = d.pnl_sol || 0;
    if (Math.abs(Y(v) - zero) >= 1) {
      const top = Math.min(Y(v), zero), bot = Math.max(Y(v), zero), r = Math.min(4, (bot - top) / 2), x0 = cx - bw / 2, x1 = cx + bw / 2;
      // rounded at the data end, square at the zero line
      const path = v >= 0
        ? `M${x0},${bot}L${x0},${top + r}Q${x0},${top} ${x0 + r},${top}L${x1 - r},${top}Q${x1},${top} ${x1},${top + r}L${x1},${bot}Z`
        : `M${x0},${top}L${x0},${bot - r}Q${x0},${bot} ${x0 + r},${bot}L${x1 - r},${bot}Q${x1},${bot} ${x1},${bot - r}L${x1},${top}Z`;
      svg.append(s("path", { class: v >= 0 ? "bar-up" : "bar-down", d: path }));
    }
    if (i % 2 === ds.length % 2 || ds.length <= 7) {
      svg.append(s("text", { x: cx, y: H - 5, "text-anchor": "middle" }, d.day.slice(8)));
    }
  });
  svg.append(s("rect", { class: "hit", x: plot.l, y: 0, width: plot.w, height: H }));
  box.replaceChildren(svg);
  attachHover(box, "daily", svg, plot, (px) => {
    const i = Math.min(ds.length - 1, Math.max(0, Math.floor((px - plot.l) / slot)));
    const d = ds[i];
    return { x: plot.l + slot * i + slot / 2, y: null,
             text: [signed(d.pnl_sol || 0, 4, " SOL"), d.day + ", " + d.trades + " trade" + (d.trades === 1 ? "" : "s")] };
  });
  $("daily-table").replaceChildren(
    h("thead", {}, h("tr", {}, h("th", {}, "Day (UTC)"), h("th", { class: "r" }, "Trades"), h("th", { class: "r" }, "Result, SOL"))),
    h("tbody", {}, ds.slice().reverse().map((d) => h("tr", {}, h("td", {}, d.day), h("td", { class: "r num" }, d.trades),
      h("td", { class: "r" }, delta(d.pnl_sol || 0, 4))))));
}

// ---- polling and the 1 s clock ---------------------------------------------------------------------------------

async function getJSON(url) {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(url + ": HTTP " + r.status);
  return r.json();
}

function renderLive() {
  if (!live) return;
  renderBar(); renderLanes(); renderClosed(); renderFeed();
}
function renderSummary() {
  if (!summary || !live) return;
  renderNumbers(); equityChart(); dailyChart();
}

async function pollLive() {
  try {
    live = await getJSON("/api/live");
    offset = live.now - Date.now() / 1000;
    liveFails = 0;
    $("page").classList.remove("stale");
    renderLive();
    if (summary && !$("numbers").childElementCount) renderSummary();
  } catch (e) {
    liveFails += 1;
    if (liveFails > 1) { $("page").classList.add("stale"); if (live) renderBar(); }
  } finally {
    setTimeout(pollLive, LIVE_MS);
  }
}
async function pollSummary() {
  try {
    summary = await getJSON("/api/summary");
    renderSummary();
  } catch (e) { /* keeps the last numbers */ } finally {
    setTimeout(pollSummary, SUMMARY_MS);
  }
}

function tick() {
  const t = now();
  for (const e of document.querySelectorAll("[data-since]")) e.textContent = dur(t - Number(e.dataset.since));
  for (const e of document.querySelectorAll("[data-until]")) e.textContent = dur(Number(e.dataset.until) - t);
  for (const e of document.querySelectorAll("[data-clock]")) e.textContent = utcTime(t, true) + " UTC";
}

let resizeTimer = null;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => { renderLive(); renderSummary(); }, 150);
});

pollLive();
pollSummary();
setInterval(tick, 1000);
