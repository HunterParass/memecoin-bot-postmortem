"""T of research/LEAD_T_OCT14.md: who buys the climb, the pump.fun app or bots, and does it tell the never-graduates? (#314)

THE TEST (pre-registered Oct 14 in research/LEAD_T_OCT14.md, commit fa58303, before any transaction was downloaded)
- Each curve trade's transaction, for the coin's own TradeEvent: APP = the pump program called at the top level,
  track_volume set, no Jito tip; ROUTED = pump reached through another program; DIRECT = the rest.
- tau_app = APP buys / classified buys over the coin's last 30 curve buys before our buy (10 minutes back at most);
  fewer than 10: missing.
- T1: tau_app in the bottom third of the set's own values flagged (the paper: less app buying, fewer graduate). On S
  (research/shadow_oct2.csv) and W (the live watches), as research/nevergrad_entry_study.py reads them.
- PASSES THE SCREEN if Fisher p < 0.05 and the skip value > 0 on S and on W; PLAUSIBLE if so on one, the same
  direction on the other; else NO.

  python research/trade_source_study.py download     # public RPC, resumable (data/tradesource/)
  python research/trade_source_study.py              # the tables
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import statistics as st
import struct
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import base58

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import margin_study as ms  # noqa: E402
import nevergrad_entry_study as nes  # noqa: E402
import stop_loss_study as sl  # noqa: E402
from memebot.constants import PUMP_PROGRAM  # noqa: E402
from memebot.data.pool_price import bonding_curve_address  # noqa: E402

OUT = ROOT / "data/tradesource"
N_BUYS, MIN_BUYS, BACK_S, MAX_PAGES = 30, 10, 600.0, 40
TRADE_EVENT = hashlib.sha256(b"event:TradeEvent").digest()[:8]
JITO_TIPS = {"96gYZGLnJYVFmbjzopPSU6QiEV5fGqZNyN9nmNhvrZU5", "HFqU5x63VTqvQss8hp11i4wVV8bD44PvwucfZ2bU7gRe",
             "Cw8CFyM9FkoMi7K7Crf6HNQqf4uEMzpKw6QNghXLvLkY", "ADaUMid9yfUytqMBgopwjb2DTLSokTSzL1zt6iGPaS49",
             "DfXygSm4jCyNCybVYYK6DwvWqjKee8pbDmJGcLWNDXjh", "ADuUkR4vqLUMWXxW9gh6D6L8pMSawimctcNZ5pGwDcEt",
             "DttWaMuVvTiduZRnguLF7jNxTgiMBZ1hyAumKUiL2KRL", "3AVi9Tg9Uo68tJfuvoKvqKNWKkC5wPdSSdeBnizKZ6jT"}


# ---- the sets: (mint, our buy time, never graduated, result in points) ---------------------------------------------

def s_rows() -> list[dict]:
    out = []
    for r in nes.shadow_rows(ROOT / "research/shadow_oct2.csv"):
        f = r["f"]
        t = datetime.strptime(f["time_utc"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
        out.append({"mint": f["mint"], "buy_t": t + float(f["minutes_to_buy"] or 0) * 60, "ng": r["ng"],
                    "ret": r["ret"], "set": "S"})
    return out


def w_rows() -> list[dict]:
    """nes.watch_rows() with each buy's mint and fill time (the same buys, the same results)."""
    rep = [json.loads(x) for x in open(ROOT / "data/nongrad/replay.jsonl")]
    by_fill = {(r["fill_ts"], r["fill"]): r for r in rep if r.get("why") == "bought" and r.get("fill_ts")}
    out = []
    for t in sl.watches():
        r = by_fill.get((t["fill_t"], t["entry"]))
        if r is None:
            continue
        out.append({"mint": r["mint"], "buy_t": t["fill_t"], "ng": not t["grad"],
                    "ret": t["ret"] * 100 - nes.COST_PTS, "set": "W"})
    return out


# ---- the transactions ----------------------------------------------------------------------------------------------

class Rpc:
    """The public endpoint, one call at a time, `gap` s apart; every throttle is printed (margin_study.Rpc slept on
    them silently, which turned a 15 s coin into 5 minutes)."""

    def __init__(self, gap: float = 1.0) -> None:
        import httpx

        self.http = httpx.Client(timeout=30.0)
        # a keyed RPC (SOLANA_RPC_URL in the environment) skips the public endpoint's throttle; never printed
        self.url = os.environ.get("SOLANA_RPC_URL") or ms.RPC_URL
        if self.url != ms.RPC_URL:
            gap = min(gap, 0.05)
        self.gap, self.last, self.calls, self.waited, self.ok = gap, 0.0, 0, 0.0, 0

    def call(self, method: str, params: list):
        for attempt in range(8):
            wait = self.last + self.gap - time.time()
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            self.calls += 1
            retry_after = 0.0
            try:
                r = self.http.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
                retry_after = float(r.headers.get("retry-after") or 0)
                d = r.json() if r.status_code == 200 else {"error": {"code": r.status_code}}
            except Exception as exc:
                d = {"error": {"code": "net", "message": str(exc)[:60]}}
            if "error" not in d:
                self.ok += 1
                if self.ok % 40 == 0:                 # clear for a while: a little faster
                    self.gap = max(0.4, self.gap * 0.95)
                return d.get("result")
            self.gap = min(2.5, self.gap * 1.3)        # throttled: slower (each 429 costs ~10 s)
            pause = min(60.0, retry_after) or 5.0 * (attempt + 1)
            print(f"   ({method}: {d['error']}; waiting {pause:.0f} s)", flush=True)
            self.waited += pause
            time.sleep(pause)
        return None


def call(rpc: "Rpc", method: str, params: list):
    return rpc.call(method, params)


def classify(tx: dict, mint: str) -> dict | None:
    """The coin's own curve trade in this transaction: side, SOL, how it was sent."""
    meta, msg = tx.get("meta") or {}, tx["transaction"]["message"]
    keys = list(msg["accountKeys"]) + (meta.get("loadedAddresses") or {}).get("writable", []) + \
        (meta.get("loadedAddresses") or {}).get("readonly", [])
    top = {keys[ix["programIdIndex"]] for ix in msg["instructions"]}
    ev = None
    for g in meta.get("innerInstructions") or []:
        for ix in g["instructions"]:
            if keys[ix["programIdIndex"]] != PUMP_PROGRAM:
                continue
            raw = base58.b58decode(ix["data"])[8:]
            if raw[:8] != TRADE_EVENT or len(raw) < 262 or base58.b58encode(raw[8:40]).decode() != mint:
                continue
            n = struct.unpack_from("<I", raw, 258)[0]
            ev = {"buy": bool(raw[56]), "sol": struct.unpack_from("<Q", raw, 40)[0] / 1e9, "track": bool(raw[225]),
                  "ix": raw[262:262 + n].decode(errors="replace")}
            break
        if ev:
            break
    if ev is None:
        return None
    pump_top, jito = PUMP_PROGRAM in top, any(k in JITO_TIPS for k in keys)
    ev.update(top=pump_top, jito=jito,
              cls="APP" if pump_top and ev["track"] and not jito else "ROUTED" if not pump_top else "DIRECT")
    return ev


def api_buys(mint: str, buy_t: float) -> list[dict] | None:
    """The curve buys in the window before our buy, newest first, from pump.fun's trade list (one call: it pages
    backwards from a time and says buy or sell, so only the buys need a getTransaction). None if it doesn't answer."""
    import httpx

    url = f"https://swap-api.pump.fun/v2/coins/{mint}/trades"
    for attempt in range(4):
        try:
            r = httpx.get(url, params={"limit": 100, "cursor": f"9999999999999999999999-{int(buy_t * 1000)}"},
                          headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}, timeout=30)
            if r.status_code == 200:
                rows = r.json().get("trades") or []
                break
        except Exception:
            pass
        time.sleep(3 * (attempt + 1))
    else:
        return None
    out = []
    for t in rows:
        try:
            ts = datetime.fromisoformat(t["timestamp"].replace("Z", "+00:00")).timestamp()
        except (KeyError, ValueError):
            continue
        if t.get("program") == "pump" and t.get("type") == "buy" and buy_t - BACK_S <= ts < buy_t and t.get("tx"):
            out.append({"signature": t["tx"], "blockTime": ts})
    return sorted(out, key=lambda s: -s["blockTime"])


def download_one(rpc: Rpc, mint: str, buy_t: float) -> dict:
    buys = api_buys(mint, buy_t)
    if buys is not None:                                     # buys only: ~40% fewer RPC calls than every trade
        trades = []
        for s in buys:
            tx = call(rpc, "getTransaction", [s["signature"], {"encoding": "json", "maxSupportedTransactionVersion": 1,
                                                                "commitment": "confirmed"}])
            c = classify(tx, mint) if tx else None
            if c is None or not c["buy"]:
                continue
            c.update(sig=s["signature"], ts=s["blockTime"])
            trades.append(c)
            if len(trades) >= N_BUYS:
                break
        return {"mint": mint, "buy_t": buy_t, "via": "pump.fun trade list", "sigs_in_window": len(buys),
                "trades": trades, "reached_window": True}
    curve = bonding_curve_address(mint)
    sigs, before, pages = [], None, 0
    while pages < MAX_PAGES:
        opts = {"limit": 1000, **({"before": before} if before else {})}
        page = call(rpc, "getSignaturesForAddress", [curve, opts]) or []
        pages += 1
        if not page:
            break
        sigs += [s for s in page if s.get("blockTime") and buy_t - BACK_S <= s["blockTime"] < buy_t and not s.get("err")]
        before = page[-1]["signature"]
        if page[-1].get("blockTime") and page[-1]["blockTime"] < buy_t - BACK_S or len(page) < 1000:
            break
    trades, buys = [], 0
    for s in sorted(sigs, key=lambda s: -s["blockTime"]):     # newest first, back from our buy
        tx = call(rpc, "getTransaction", [s["signature"], {"encoding": "json", "maxSupportedTransactionVersion": 1,
                                                            "commitment": "confirmed"}])
        if not tx:
            continue
        c = classify(tx, mint)
        if c is None:
            continue
        c.update(sig=s["signature"], ts=s["blockTime"])
        trades.append(c)
        buys += c["buy"]
        if buys >= N_BUYS:
            break
    return {"mint": mint, "buy_t": buy_t, "pages": pages, "sigs_in_window": len(sigs), "trades": trades,
            "reached_window": pages < MAX_PAGES}


def download() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rpc = Rpc()
    rows = w_rows() + s_rows()      # W first: the fresher set, done sooner
    print(f"{len(rows)} buys: S {sum(r['set'] == 'S' for r in rows)}, W {sum(r['set'] == 'W' for r in rows)}", flush=True)
    for k, r in enumerate(rows):
        f = OUT / f"{r['set']}_{r['mint']}_{int(r['buy_t'])}.json"
        if f.exists():
            continue
        d = download_one(rpc, r["mint"], r["buy_t"])
        f.write_text(json.dumps(d))
        print(f"  {k + 1}/{len(rows)} {r['set']} {r['mint'][:6]} ng={r['ng']}: {len(d['trades'])} trades, "
              f"{sum(t['buy'] for t in d['trades'])} buys, {rpc.calls} calls, {rpc.waited:.0f} s throttled, gap {rpc.gap:.2f} s", flush=True)


# ---- the tables ----------------------------------------------------------------------------------------------------

def shares(trades: list[dict], n: int) -> dict | None:
    buys = [t for t in trades if t["buy"]][:n]
    if len(buys) < MIN_BUYS:
        return None
    k = len(buys)
    return {"app": sum(t["cls"] == "APP" for t in buys) / k, "routed": sum(t["cls"] == "ROUTED" for t in buys) / k,
            "direct": sum(t["cls"] == "DIRECT" for t in buys) / k, "jito": sum(t["jito"] for t in buys) / k,
            "n": k}


def with_features(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        f = OUT / f"{r['set']}_{r['mint']}_{int(r['buy_t'])}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        out.append({**r, "f": {f"{k}_{n}": v for n in (N_BUYS, 15) for k, v in (shares(d["trades"], n) or {}).items()},
                    "all": d["trades"]})
    return out


def flag_rows(rows, key, bottom: bool):
    vals = sorted(r["f"][key] for r in rows if key in r["f"])
    if len(vals) < 6:
        return None, []
    cut = vals[len(vals) // 3 - 1] if bottom else vals[len(vals) - len(vals) // 3]
    return cut, [(r, (r["f"][key] <= cut) if bottom else (r["f"][key] >= cut)) for r in rows if key in r["f"]]


def read(label, rows, key, bottom, quiet=False):
    cut, use = flag_rows(rows, key, bottom)
    if len(use) < 10:
        print(f"   {label}: too few coins")
        return None
    rs, fs = [r for r, _ in use], [f for _, f in use]
    a = sum(r["ng"] and f for r, f in use)
    b = sum((not r["ng"]) and f for r, f in use)
    c = sum(r["ng"] and not f for r, f in use)
    d = sum((not r["ng"]) and not f for r, f in use)
    p = nes.fisher_greater(a, b, c, d)
    v = nes.skip_value(rs, fs)
    lo, hi = nes.boot_ci(rs, fs)
    fl = [r["ret"] for r, f in use if f]
    print(f"   {label}: {'<=' if bottom else '>='} {cut:.3f} flags {a + b} of {len(use)}: never graduated {a}/{a + b} "
          f"({a / max(1, a + b):.0%}) vs {c}/{c + d} ({c / max(1, c + d):.0%}), Fisher p {p:.3f}; flagged avg "
          f"{st.mean(fl) if fl else float('nan'):+.1f}, skip value {v:+.1f} [{lo:+.1f}, {hi:+.1f}]")
    return {"p": p, "v": v, "a": a, "b": b, "c": c, "d": d}


def auc_line(rows, key, shuffles=4000, seed=11):
    use = [r for r in rows if key in r["f"]]
    pos = [r["f"][key] for r in use if r["ng"]]
    neg = [r["f"][key] for r in use if not r["ng"]]
    a = nes.auc(pos, neg)
    if a is None:
        return "n/a"
    rng = random.Random(seed)
    vals, labels = [r["f"][key] for r in use], [r["ng"] for r in use]
    extreme = 0
    for _ in range(shuffles):
        rng.shuffle(labels)
        x = nes.auc([v for v, l in zip(vals, labels) if l], [v for v, l in zip(vals, labels) if not l])
        extreme += abs(x - 0.5) >= abs(a - 0.5)
    return f"AUC {a:.2f} (never-graduates' value above a graduate's; permutation p {extreme / shuffles:.2f})"


def main() -> None:
    sets = {"S": with_features(s_rows()), "W": with_features(w_rows())}
    allt = [t for rows in sets.values() for r in rows for t in r["all"]]
    print("T: the pump.fun app's share of the climb's last 30 buys (research/LEAD_T_OCT14.md)")
    print(f"   {len(allt)} curve trades classified: " + ", ".join(f"{k} {v / len(allt):.0%}" for k, v in
                                                                Counter(t["cls"] for t in allt).most_common()))
    print("   buys: " + ", ".join(f"{k} {v}" for k, v in Counter(t["cls"] for t in allt if t["buy"]).most_common())
          + f"; Jito-tipped {sum(t['jito'] for t in allt) / len(allt):.0%} of trades; instructions "
          + ", ".join(f"{k} {v}" for k, v in Counter(t["ix"] for t in allt).most_common()))
    verdicts = {}
    for name, rows in sets.items():
        have = [r for r in rows if f"app_{N_BUYS}" in r["f"]]
        print(f"\n== {name}: {len(have)} of {len(rows)} buys with {MIN_BUYS}+ classified buys "
              f"({sum(r['ng'] for r in have)} never graduated)")
        if have:
            ng = [r["f"][f"app_{N_BUYS}"] for r in have if r["ng"]]
            gr = [r["f"][f"app_{N_BUYS}"] for r in have if not r["ng"]]
            print(f"   tau_app median: never-graduates {st.median(ng) if ng else float('nan'):.2f}, graduates "
                  f"{st.median(gr) if gr else float('nan'):.2f}; all {st.median(ng + gr):.2f}")
        verdicts[name] = read("T1 (pre-registered) tau_app bottom third", have, f"app_{N_BUYS}", True)
        print("   reported, not decided:")
        print(f"     tau_app {auc_line(have, f'app_{N_BUYS}')}")
        use = [r for r in have if r["f"][f"app_{N_BUYS}"] < 0.3]
        if use and len(use) < len(have):
            a = sum(r["ng"] for r in use)
            rest = [r for r in have if r["f"][f"app_{N_BUYS}"] >= 0.3]
            print(f"     the paper's cut (tau_app under 0.3): {len(use)} coins, never graduated {a / len(use):.0%} vs "
                  f"{sum(r['ng'] for r in rest) / len(rest):.0%}")
        else:
            print(f"     the paper's cut (tau_app under 0.3): {len(use)} of {len(have)} coins under it")
        for key, bottom in ((f"app_15", True), (f"routed_{N_BUYS}", False), (f"routed_{N_BUYS}", True),
                            (f"direct_{N_BUYS}", False), (f"direct_{N_BUYS}", True), (f"jito_{N_BUYS}", False)):
            read(f"  {key} {'bottom' if bottom else 'top'} third", have, key, bottom)
    s, w = verdicts.get("S"), verdicts.get("W")
    ok = lambda m: bool(m) and m["p"] < 0.05 and m["v"] > 0           # noqa: E731
    same = lambda m: bool(m) and m["v"] > 0 and m["a"] / max(1, m["a"] + m["b"]) > m["c"] / max(1, m["c"] + m["d"])  # noqa: E731
    if ok(s) and ok(w):
        v = "PASSES THE SCREEN (record it in the bot, a shadow variant; F decides)"
    elif (ok(s) and same(w)) or (ok(w) and same(s)):
        v = "PLAUSIBLE (record it, no variant)"
    else:
        v = "NO (nothing built)"
    print(f"\nT1 VERDICT (as pre-registered): {v}")


if __name__ == "__main__":
    if sys.argv[1:] == ["download"]:
        download()
    else:
        main()
