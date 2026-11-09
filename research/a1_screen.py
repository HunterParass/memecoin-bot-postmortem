"""Screen A1: is there a second BOOST? (registered Nov 6 by the owner's yes; research/MECHANICAL_FLOWS_NOV06.md, A1)

A mechanism screen, no prices or returns: a regular, fixed-size buyer that is big next to its pool, the kind of flow
BOOST is (pump.fun's buyback, ~0.36% of the pool a buy). FROZEN Nov 6, before the first scan:

- WHAT RUNS: each Monday 00:00-01:00 UTC from 2026-11-09 to 2027-01-04 (9 scans), `record`: research/
  mechanical_flows_probe.py's scan of the 40 busiest Solana pools once pump.fun's venues and coins (BOOST blinding)
  and stable pairs are left out, its scan of the two largest pools of PUMP, RAY, MPLX, JTO, ORCA, JUP and BONK, and the
  live orders of Jupiter's legacy DCA program. Each scan is kept as research/a1_screen/scan_<UTC date>.json. (Nov 6,
  before the first scan: the probe read only the top 40 before leaving pump.fun's out, 8 pools, so it now pages on to
  40; and graduated pump.fun coins on other venues are left out too: EXPOSURE_LOG.md, Amendments.)
- A CANDIDATE: one wallet in one pool with 10+ buys among the pool's last 300 prints, its gaps' coefficient of
  variation under 0.5 and its sizes' under 0.25, its median buy >= 0.25% of the pool's reserve, its buys in the window
  adding to >= 2% of the reserve, seen in 2+ weekly scans (the same wallet and pool). Not a candidate: a wallet filling
  one person's orders, since front-running a person is a sandwich: `read` names every candidate whose median gap and
  size match a live DCA order into the same token (within 20%), for that judgement.
- READ ONCE, on or after 2027-01-04 (after that day's scan): FOUND (register a front-run test for that agent before
  reading any of its prices) or NONE (close the topic until a new mechanism appears). The verdict goes into
  research/a1_screen/verdict.json; later reads repeat it.
- AMENDED Nov 9 (REVIEW15, research/REVIEW15_STATS_NOV08.md section 3, the owner's yes; EXPOSURE_LOG.md, Amendments),
  as the first scan was being recorded, with no candidate seen:
  A1-1: a candidate is also a net buyer: its sells in the same window (recorded per regular wallet since Nov 8, before
  the first scan) under MAX_SELL_SHARE (25%) of its buys. A two-sided market maker with clock-like buys isn't a BOOST.
  A1-2: `record` retries a scan GeckoTerminal didn't answer up to RETRIES times, RETRY_WAIT_S apart, inside the hour.
  A1-3: the verdict needs a scan on or after Jan 4 and at least MIN_WEEKS of the 9 weekly scans; until then it isn't
  read and the decision moves to the next Monday's scan (`record` runs on until LAST_EXTRA while no verdict is kept).

  python research/a1_screen.py record          # one weekly scan (~15 min: GeckoTerminal at one call every 12 s)
  python research/a1_screen.py read            # the candidates so far; the verdict only from 2027-01-04
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "research"))
OUT = ROOT / "research" / "a1_screen"
TOKENS = {   # the buyback tokens' mints (research/MECHANICAL_FLOWS_NOV06.md)
    "PUMP": "pumpCmXqMfrsAkQ5r49WcJnRayYRqmXz6ae8H7H9Dfn",
    "RAY": "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R",
    "MPLX": "METAewgxyPbgwsseH8T16a39CQ5VyVxZi9zXiDPY18m",
    "JTO": "jtojtomepa8beP8AuQc6eXt5FriJwfFMwQx2v2f9mCL",
    "ORCA": "orcaEKTdK7LKz57vaAYr9QeNsVEPfiu6QeMU1kektZE",
    "JUP": "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",
    "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
}
TOP = 40
FIRST, LAST = "2026-11-09", "2027-01-04"
MIN_BUYS, MAX_CV_GAP, MAX_CV_USD = 10, 0.5, 0.25
MIN_SHARE, MIN_SUM_SHARE, MIN_SCANS = 0.0025, 0.02, 2
MAX_SELL_SHARE = 0.25                 # A1-1 (Nov 9): a candidate's sells under 25% of its buys
RETRIES, RETRY_WAIT_S = 3, 600        # A1-2 (Nov 9)
MIN_WEEKS, LAST_EXTRA = 7, "2027-02-01"   # A1-3 (Nov 9): the verdict's scans; later Mondays while it waits
DCA_MATCH = 0.20
# USDC and USDT: an order funded in them has its size in dollars
USD_MINTS = {"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def record(now: float | None = None) -> Path | None:
    """One weekly scan, saved; None (nothing saved) when GeckoTerminal answered nothing: a blocked scan mustn't count
    as a week with no candidate."""
    import mechanical_flows_probe as mf

    now = time.time() if now is None else now
    # one call: a token's pool that is also among the busiest is then scanned and saved once (the frozen text;
    # REVIEW14: two calls saved it twice, doubling a candidate's scan count)
    pools = mf.scan_rows(list(TOKENS.values()), TOP)
    if not any(p["prints"] for p in pools):
        return None
    orders = mf.dca_rows(None)
    live = [{"outm": r["outm"], "inm": r["inm"], "per": r["per"], "freq": r["freq"]}
            for r in mf.dca_live(orders, now)]
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"scan_{day_of(now)}.json"
    path.write_text(json.dumps({"at": now, "pools": pools, "dca_ok": bool(orders), "dca_live": live}, indent=1))
    return path


def scans() -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(OUT.glob("scan_*.json"))]


def candidates(data: list[dict]) -> list[dict]:
    """Every wallet and pool meeting the numbers in 2+ scans, with the DCA orders it may be filling."""
    hits: dict[tuple, list] = {}
    for d in data:
        for pool in d["pools"]:
            reserve = pool.get("reserve") or 0.0
            for w in pool.get("regular") or []:
                if (reserve and w["buys"] >= MIN_BUYS and w["cv_gap"] < MAX_CV_GAP and w["cv_usd"] < MAX_CV_USD
                        and w["usd"] >= MIN_SHARE * reserve and w["sum_usd"] >= MIN_SUM_SHARE * reserve
                        # A1-1: a net buyer (a scan without sells can't show it, so it can't make a candidate)
                        and w.get("sells", w["buys"]) < MAX_SELL_SHARE * w["buys"]):
                    hits.setdefault((w["wallet"], pool["pool"]), []).append(
                        {"day": day_of(d["at"]), "name": pool["name"], "token": pool["token"], "usd": w["usd"],
                         "gap_s": w["gap_s"], "share": w["usd"] / reserve, "dca": d.get("dca_live") or []})
    out = []
    for (wallet, pool), seen in hits.items():
        if len({s["day"] for s in seen}) < MIN_SCANS:
            continue
        last = seen[-1]
        dca = [o for o in last["dca"] if o["outm"] == last["token"]
               and abs(o["freq"] - last["gap_s"]) <= DCA_MATCH * max(o["freq"], 1) and _size_matches(o, last["usd"])]
        out.append({"wallet": wallet, "pool": pool, "name": last["name"], "scans": len(seen),
                    "median_usd": last["usd"], "gap_s": last["gap_s"], "share": last["share"], "dca_like": len(dca)})
    return sorted(out, key=lambda c: -c["share"])


def _size_matches(order: dict, usd: float) -> bool:
    """The frozen text matches a DCA order by gap AND size (REVIEW14, Nov 8: only the gap was checked). An order funded
    in USDC or USDT has its size in dollars (6 decimals); one funded in another token can't be priced here without a
    price, so its gap alone decides (flagging more, never fewer)."""
    if order.get("inm") in USD_MINTS:
        return abs(order.get("per", 0) / 1e6 - usd) <= DCA_MATCH * max(usd, 1e-9)
    return True


def read(now: float | None = None) -> str:
    now = time.time() if now is None else now
    vpath = OUT / "verdict.json"
    if vpath.exists():
        v = json.loads(vpath.read_text())
        return f"A1 VERDICT (kept {v['day']}): {v['verdict']}"
    data = scans()
    found = candidates(data)
    lines = [f"A1: {len(data)} weekly scans ({', '.join(day_of(d['at']) for d in data) or 'none yet'}); "
             f"{len(found)} candidates seen in {MIN_SCANS}+ scans"]
    no_dca = [day_of(d["at"]) for d in data if not d.get("dca_ok", True)]
    if no_dca:
        lines.append(f"  the DCA orders couldn't be read on {', '.join(no_dca)}: judge those weeks' candidates by hand")
    for c in found:
        lines.append(f"  {c['wallet'][:8]}… in {c['name']}: {c['scans']} scans, ~US${c['median_usd']:,.0f} every "
                     f"~{c['gap_s']:.0f} s ({c['share']:.2%} of the reserve)"
                     + (f"; matches {c['dca_like']} live DCA order(s): judge whether it fills a person's order"
                        if c["dca_like"] else ""))
    if day_of(now) < LAST:
        lines.append(f"  not read yet: the decision is on or after {LAST}")
        return "\n".join(lines)
    days = [day_of(d["at"]) for d in data]
    if not any(d >= LAST for d in days) or len(days) < MIN_WEEKS:   # A1-3
        lines.append(f"  not read yet: the verdict needs a scan on or after {LAST} and {MIN_WEEKS}+ weekly scans "
                     f"(has {len(days)}); the decision moves to the next Monday's scan")
        return "\n".join(lines)
    verdict = "FOUND" if found else "NONE"
    vpath.write_text(json.dumps({"day": day_of(now), "verdict": verdict, "candidates": found}, indent=1))
    lines.append(f"A1 VERDICT: {verdict}" + (" (register a front-run test before reading any of its prices)"
                                            if found else " (closed until a new mechanism appears)"))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["record", "read"])
    a = ap.parse_args(argv)
    if a.cmd == "record":
        today = day_of(time.time())
        waiting = today > LAST and not (OUT / "verdict.json").exists() and today <= LAST_EXTRA   # A1-3
        if not (FIRST <= today <= LAST or waiting):
            print(f"A1 records only from {FIRST} to {LAST}: nothing done")
            return 0
        path = None
        for attempt in range(RETRIES):   # A1-2
            path = record()
            if path is not None:
                break
            if attempt + 1 < RETRIES:
                print(f"A1 scan attempt {attempt + 1} got no answer; retrying in {RETRY_WAIT_S // 60} min")
                time.sleep(RETRY_WAIT_S)
        if path is None:
            print(f"A1 scan FAILED {RETRIES} times: GeckoTerminal answered nothing; nothing saved")
            return 1
        print(f"recorded {path}")
    print(read())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
