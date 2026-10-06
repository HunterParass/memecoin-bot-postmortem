"""Do advertised coins pump? Paid promotion vs jackpots on BOOST coins (Oct 6, Ideas #250).

Creators and their friends pay to promote coins: DexScreener sells token profiles ("Enhanced Token Info"), ads,
trending-bar spots, community takeovers and "boosts", and its public API lists every paid order and boost for a
coin with the payment time. pump.fun shows the socials a creator set at launch. The question for our bot: is a
coin that is advertised more likely to be a jackpot, and does it matter WHEN the money was paid?

  - before our buy (the look's fill): a signal the bot could use
  - between the buy and the 300 s sale: promotion during the BOOST (does it lift our sale?)
  - after the sale: a reaction to a pump, or an attempt to keep it going (does the coin keep running, #249?)

For Oct 4-5's graduated BOOST coins that climbed (research/boost_cliff_study.py's 1-second prices): our rule's trade
at 300 s, jackpots (3x+), and "let winners run" (#249), split by each kind of promotion.

  python research/promotion_study.py --cliff data/cliff --out data/promo
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import statistics as st
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.data.pumpfun import PumpFunApi  # noqa: E402
from memebot.strategy.boost import runner_exit  # noqa: E402

LOOK_S, FILL_S = 15.0, 7.0


def coins(folder: Path) -> list[dict]:
    out = []
    for f in folder.glob("*.json"):
        d = json.loads(f.read_text())
        cs = sorted({c[0]: c for c in d.get("candles") or []}.values())
        g = d.get("g")
        if not cs or not g or d.get("boost_mode") == "NONE" or g - d["created_ms"] / 1000 < 60:
            continue
        curve = [c for c in cs if c[0] < g]
        if not curve:
            continue
        gp = curve[-1][2]
        ts = [c[0] for c in cs]

        def at(t):
            i = bisect.bisect_right(ts, t) - 1
            return cs[i][2] if i >= 0 else None
        t85 = next((t for t, _, c in curve if t >= g - 90 and c >= 0.85 * gp), None)
        if t85 is None or g - t85 < LOOK_S + FILL_S:
            continue
        te = t85 + LOOK_S + FILL_S
        e, sale = at(te), at(g + 300)
        if not e or not sale:
            continue
        res = runner_exit([[c[0], c[2]] for c in cs], g, e)
        out.append({"mint": d["mint"], "symbol": d.get("symbol"), "g": g, "te": te, "ret": sale / e,
                    "run": res[1] if res and res[1] is not None else sale / e,
                    "after900": (at(g + 900) or 0) / e})
    return out


async def fetch(rows: list[dict], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=20, headers={"User-Agent": "Mozilla/5.0"}) as c:
        for r in rows:
            f = out / f"{r['mint']}.dex.json"
            if f.exists():
                continue
            for _ in range(5):
                resp = await c.get(f"https://api.dexscreener.com/orders/v1/solana/{r['mint']}")
                if resp.status_code == 429:
                    await asyncio.sleep(10)
                    continue
                f.write_text(resp.text if resp.status_code == 200 else '{"orders": [], "boosts": []}')
                break
            await asyncio.sleep(1.1)                    # DexScreener: 60 requests a minute
    api = PumpFunApi(rate_per_s=0.4)
    api.max_retry_wait_s, api.max_retries = 90.0, 6
    try:
        for r in rows:
            f = out / f"{r['mint']}.pump.json"
            if f.exists():
                continue
            try:
                d = await api.coin(r["mint"]) or {}
            except Exception as exc:
                print(r["mint"][:8], exc, flush=True)
                continue
            f.write_text(json.dumps({k: d.get(k) for k in ("twitter", "telegram", "website", "description",
                                                            "created_timestamp", "reply_count")}))
    finally:
        await api.close()


def features(r: dict, out: Path) -> dict | None:
    fd, fp = out / f"{r['mint']}.dex.json", out / f"{r['mint']}.pump.json"
    if not fd.exists():
        return None
    dex = json.loads(fd.read_text() or "{}")
    pays = [(o.get("type", "order"), o.get("paymentTimestamp", 0) / 1000) for o in dex.get("orders") or []]
    pays += [("boost", b.get("paymentTimestamp", 0) / 1000) for b in dex.get("boosts") or []]
    pump = json.loads(fp.read_text()) if fp.exists() else {}
    socials = sum(bool(pump.get(k)) for k in ("twitter", "telegram", "website"))
    return {
        "paid before our buy": any(t and t <= r["te"] for _, t in pays),
        "paid during the BOOST (buy to 300 s)": any(r["te"] < t <= r["g"] + 300 for _, t in pays),
        "paid in the hour after the sale": any(r["g"] + 300 < t <= r["g"] + 3600 for _, t in pays),
        "ever paid (by now)": bool(pays),
        "DexScreener profile ever": any(k == "tokenProfile" for k, _ in pays),
        "socials: X/Telegram/site set": socials > 0 if fp.exists() else None,
        "all three socials": socials == 3 if fp.exists() else None,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cliff", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--analyse", action="store_true")
    args = ap.parse_args()
    rows = coins(Path(args.cliff))
    out = Path(args.out)
    if not args.analyse:
        asyncio.run(fetch(rows, out))
    for r in rows:
        r["f"] = features(r, out)
    rows = [r for r in rows if r["f"]]
    print(f"{len(rows)} of our rule's coins (Oct 4-5 graduates); multiples of our buy, before costs")
    print(f"   all: trade at 300 s avg {st.mean(r['ret'] for r in rows) - 1:+.1%}, 3x+ {sum(r['ret'] >= 3 for r in rows)}; "
          f"let run (#249) avg {st.mean(r['run'] for r in rows) - 1:+.1%}; held to 900 s {st.mean(r['after900'] for r in rows) - 1:+.1%}")
    for k in rows[0]["f"]:
        yes = [r for r in rows if r["f"].get(k) is True]
        no = [r for r in rows if r["f"].get(k) is False]
        if len(yes) < 5 or len(no) < 5:
            print(f"   {k}: {len(yes)} yes, {len(no)} no (too few to compare)")
            continue

        def cell(sel):
            return (f"{len(sel):3d} coins: 300 s avg {st.mean(r['ret'] for r in sel) - 1:+6.1%} (median "
                    f"{st.median(r['ret'] for r in sel) - 1:+5.1%}), 3x+ {sum(r['ret'] >= 3 for r in sel) / len(sel):4.0%}, "
                    f"let run {st.mean(r['run'] for r in sel) - 1:+6.1%}, at 900 s {st.mean(r['after900'] for r in sel) - 1:+6.1%}")
        print(f"\n   {k}\n      yes {cell(yes)}\n      no  {cell(no)}")


if __name__ == "__main__":
    main()
