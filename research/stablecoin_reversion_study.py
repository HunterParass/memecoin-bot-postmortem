"""Stablecoin deviations: buy the cheaper dollar when USDT/USDC strays from its norm, swap back when it returns. Does
it pay on Solana, and how much at US$1,000? (Oct 26; research/BEYOND_MEMECOINS_OCT26.md, candidate "stablecoin")

MECHANISM: USDC and USDT are each redeemable for a dollar by their issuers, but only for large, verified accounts;
everyone else trades one for the other on venues. A seller in a hurry (an exchange's net outflow, a fund de-risking
one issuer, a bank scare like USDC's in March 2023) pushes one below the other; mint/redeem arbitrage by the issuers'
direct customers pulls it back over hours to days. A patient holder of dollars is paid for providing that liquidity.

DATA: Binance spot USDCUSDT 1-hour candles (data.binance.vision), Dec 2018 - Sep 2026 (Binance converted USDC to BUSD
Oct 2022 - Feb 2023: no candles then). The Solana pools track Binance's price closely (the live sweeps in
research/beyond_recorder.py: Jupiter bought 1,001.105 USDT for 1,000 USDC while Binance's USDCUSDT was 1.00110-1.00111,
Oct 26), and Solana-native stablecoins (PYUSD, USDG, USD1) have only GeckoTerminal's 180 days, shown after the
verdict as a check.
COSTS: a Jupiter USDC<->USDT swap at US$1,000 crossed a spread of ~0.02 bps in the sweeps, plus ~0.0001 SOL of fees a
transaction (~0.1 bp on US$1,000 each way). Primary 1 bp a round trip (room for a moved quote), stress 5 bps.

THE RULE FAMILY (one position at a time, decided on an hour's close, done at the next hour's open):
  p = USDCUSDT (USDT a USDC); the deviation d = p / reference - 1, the reference being
    R1 the peg (1.0000)  or  R2 the median of the previous 168 hourly closes (the week's norm);
  enter when |d| >= THETA: d above -> swap USDC into USDT (USDC is rich), d below -> USDT into USDC;
  exit when d has come back to the reference (X1) or half way (X2, |d| <= THETA/2), or after 14 days;
  return in the currency started from: p_in / p_out - 1 (holding USDT) or p_out / p_in - 1 (holding USDC);
  THETA in {3, 5, 10, 20} bps: 4 x 2 x 2 = 16 versions.

PRE-REGISTERED (written before any result was read, Oct 26):
  TRAIN  entries and exits Dec 2018 - Dec 2023: all 16 versions; the pick is the highest mean net a trade x trades
         (the total, since trades are tiny and frequency matters) among versions with 30+ trades; frozen in FROZEN.
  TEST   Jan 2024 - Sep 2026, read once on the frozen version: EDGE if the mean net a trade has a 95% interval
         (resampling whole calendar weeks) above 0; otherwise NO EDGE. (No drift control: a dollar against a dollar
         has no drift to earn by holding.)
  After the verdict, deciding nothing: the stress cost, the best weeks' share, dollars a month at US$1,000; and the
  frozen rule on Solana-native PYUSD, USDG and USD1 against USDC (GeckoTerminal, the last 180 days) with --solana.

  python research/stablecoin_reversion_study.py --download | --train | --test | --solana
  python research/stablecoin_reversion_study.py --sweeps data/beyond/rec_20261026_0204.jsonl   # live quotes, Oct 26
  python research/stablecoin_reversion_study.py --forward data/beyond/stables_*.jsonl          # F2, read once

RESULTS (run Oct 26; FROZEN written before --test ran; nothing committed, per the task)
  The series (USDCUSDT - 1, bps, hourly closes): 2019 5th-95th -72 to +116 (an immature market); 2021 -13 to +3;
  2023 -12 to +8 with the March USDC depeg (min -872); 2024 -9 to +11; 2025 -7 to +6; 2026 -3.5 to +11, median +4
  (on Oct 26 USDC stood +11 bps over USDT on Binance and on Solana alike).
  TRAIN (Dec 2018 - Dec 2023), 16 versions at 1 bp: all 16 positive with intervals above 0 (+3.3 to +34 bps a trade),
  the 2019 swings and the 2023 depeg helping. Pick by the total: 3 bps from the 7-day median, back to it (1,416
  trades, +4.28 bps [+3.52, +5.04]).
  TEST (Jan 2024 - Sep 2026), frozen, 314 trades, 79% won, median hold 22 h: +1.42 bps [+1.05, +1.80] a trade ->
  EDGE (as registered). But: at 5 bps a round trip -2.58 bps (it lives only at Solana's ~0.3 bp real cost);
  best 5 of 128 weeks 32% of the total; 2024 +1.59, 2025 +1.47, 2026 +0.59 [-0.36, +1.38] (fading). At US$1,000:
  +US$1.36 a month (9.5 round trips a month), about +1.6% a year on idle dollars.
  SOLANA-NATIVE (--solana, deciding nothing; the rule frozen on Binance's USDCUSDT applied unchanged, so out of
  sample for these coins; GeckoTerminal hourly candles of the deepest pool against USDC, Mar - Oct 2026): PYUSD 8
  trades +32 bps [+5, +104]; USDG 39 trades +28 bps [+18, +42], median hold 2 h; USD1 69 trades +13 bps [+7, +21],
  median hold 15 h. Kept to entry hours whose pool traded US$1,000+ (a fill the size of the account): USDG 27 trades
  +24.9 bps [+15.5, +34.3], USD1 57 trades +12.4 bps [+5.0, +22.6]: about US$10 a month each at US$1,000. But the best
  5 weeks hold 70-75% of each total, and these are one pool's trade prices, not Jupiter's route at the time (see
  --sweeps for today's comparison). USD1 sits near USDT (-11 bps to USDC on Oct 26), USDG and PYUSD near USDC.
  One US$1,000 balance taking whichever of PYUSD/USDG/USD1 signals first, one position at a time, US$1,000+ entry
  hours only: 80 trades in 6.9 months, +16.1 bps [+9.1, +24.9] a trade, +US$18.6 a month (~22% a year), 55 of them
  USD1. On Oct 26 (--sweeps, 22 sweeps 02:04-09:43 UTC) Jupiter's quoted mid matched those pools' hourly candles
  within 1.2 bps (median +0.3 to +0.8); the signal hours, the ones that matter, aren't checked. Jupiter's own mids
  that day, against USDC: USDT -12.2 bps, USD1 -12.3, USDS -0.9, USDe -0.5, USDG +0.3, PYUSD +1.7 (median).
  The risk the rule takes: it buys a coin that is cheap because its holders doubt the issuer (USD1: World Liberty
  Financial; USDG: Paxos); in a real failure the 14-day cap sells at the loss.
  THE FILL CHECK: GeckoTerminal's hourly open is the previous close (100% of consecutive hours), so these trades
  bought at the signal hour's last trade price. Filled an hour late, entry and exit both (the next hour's close):
  PYUSD -1.4 bps [-2.6, +0.2], USDG -0.1 [-5.0, +6.0], USD1 +1.0 [-1.0, +4.0]. That moves the exit too; with the
  rule's own exit and only the entry late, minute by minute (research/stablecoin_minutes_check.py): USD1 keeps
  +12.9 bps 5 minutes late and +8.0 30 minutes late, USDG +12.0 at 5 and +7.7 at 15, PYUSD's are gone in 5; one
  US$1,000 balance +8.0 bps [+3.5, +13.5] a trade 5 minutes late, ~US$8.5 a month. A bot quoting Jupiter every
  minute might keep that; an hourly one doesn't. Forward test F2 registers the minute watcher.
  Binance's USDC/USDT result is slow and survives an hour's delay on both legs: +0.91 bps [+0.57, +1.27] an hour
  late, +0.75 [+0.38, +1.11] two hours late.
  A caution found after the verdict: Binance's USDCUSDT tick was 1 bp until 2025 (0.1 bp in 2026), so hourly
  last-trade prices bounce between bid and ask; up to ~1 bp of TEST's 2.42 bps gross a trade could be that bounce.
  2026 alone, with the fine tick, is ~1.6 bps gross. Against Solana's real ~0.3 bp round trip, the honest range is
  about +1 to +2 bps a trade.
  What it means: the reversion is real and held out. On USDC/USDT it is worth about a dollar a month at this size, a
  "where to park idle stablecoins" rule, robust to an hour or two of delay. On the thinner Solana-native coins (USD1,
  USDG) the same frozen rule made 12-25 bps a trade out of sample at the pools' last prices, ~8 bps with a 5-30
  minute delay, nothing for an hourly bot: a lead for a minute-by-minute watcher (F2), on one pool's prices, 70-75%
  of it from 5 weeks. Variants tried: 16 (the Solana-native runs added none).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np

sys.path.insert(0, "research")
from beyond_common import ci_str, concentration, download_spot, load_spot, ts, week_ci  # noqa: E402

TRAIN = (ts(2018, 12), ts(2024))
TEST = (ts(2024), ts(2026, 10))
COST, STRESS = 0.0001, 0.0005
THETAS = (0.0003, 0.0005, 0.0010, 0.0020)
REFS = ("R1 peg", "R2 7-day median")
EXITS = ("X1 back to ref", "X2 half way")
MAX_HOLD = 14 * 24
MIN_TRADES = 30
FROZEN: tuple[int, int, int] | None = (0, 1, 0)   # TRAIN's pick (Oct 26): 3 bps from the 7-day median, back to it
GT_DIR = Path("data/beyond/gt")
# Solana pools against USDC with the most liquidity (GeckoTerminal, Oct 26); price of the first token in USDC
SOLANA_POOLS = {"PYUSD": None, "USDG": None, "USD1": None}
MINTS = {"PYUSD": "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo",
         "USDG": "2u1tszSeqZ3qBWF3uNGPFc8TzMk2tdiwknnRMWGWjGWH",
         "USD1": "USD1ttGY1N17NEEHLmELoaybftRBUSErhqYiQzvEmuB"}
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"


def simulate(t: np.ndarray, o: np.ndarray, c: np.ndarray, th: float, ref: int, ex: int, lo: float, hi: float,
             cost: float = COST, late: int = 0):
    """[(entry time, net return)] for one series of hourly bars (open time, open, close), entries and exits inside
    [lo, hi). A gap in the bars (a missing hour) ends nothing by itself, but an entry needs 168 consecutive closes for
    R2 and an exit happens at the first bar after the exit condition. `late`: fill both the entry and the exit that
    many hours later (GeckoTerminal's open is the previous close, so late=1 is the next hour's close)."""
    out = []
    n = len(t)
    i = 169
    while i < n - 1:
        if not lo <= t[i] < hi:
            i += 1
            continue
        r = 1.0 if ref == 0 else float(np.median(c[i - 168:i]))
        if ref == 1 and t[i] - t[i - 168] != 168 * 3600:
            i += 1
            continue
        d = c[i] / r - 1
        if abs(d) < th:
            i += 1
            continue
        side = 1 if d > 0 else -1          # +1: USDC rich, hold USDT
        e = i + 1
        if e + late >= n:
            break
        p_in = o[e + late]
        j = e
        while j < n - 1:
            rj = 1.0 if ref == 0 else float(np.median(c[j - 168:j]))
            dj = c[j] / rj - 1
            done = (side * dj <= 0) if ex == 0 else (side * dj <= th / 2)
            if done or t[j] - t[e] >= MAX_HOLD * 3600:
                break
            j += 1
        x = j + 1
        if x + late >= n or t[x + late] >= hi:
            break
        p_out = o[x + late]
        g = p_in / p_out - 1 if side > 0 else p_out / p_in - 1
        out.append((t[e], g - cost, side, (t[x] - t[e]) / 3600))
        i = x
    return out


def run(series, v, lo, hi, cost=COST):
    rows = [r for (t, o, c) in series for r in simulate(t, o, c, THETAS[v[0]], v[1], v[2], lo, hi, cost)]
    return (np.array([r[0] for r in rows]), np.array([r[1] for r in rows]), np.array([r[2] for r in rows]),
            np.array([r[3] for r in rows]))


def vname(v) -> str:
    return f"theta {THETAS[v[0]] * 1e4:.0f} bps, {REFS[v[1]]}, {EXITS[v[2]]}"


def binance():
    a = load_spot("USDCUSDT", "1h")
    return [(a[:, 0], a[:, 1], a[:, 4])]


def gt_pool(sym: str) -> str:
    c = httpx.Client(timeout=30)
    d = c.get(f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{MINTS[sym]}/pools", params={"page": 1})
    best = None
    for p in d.json()["data"]:
        rel = p["relationships"]
        ids = {rel["base_token"]["data"]["id"], rel["quote_token"]["data"]["id"]}
        if f"solana_{USDC}" in ids and f"solana_{MINTS[sym]}" in ids:
            liq = float(p["attributes"]["reserve_in_usd"] or 0)
            if best is None or liq > best[1]:
                best = (p["attributes"]["address"], liq, rel["base_token"]["data"]["id"] == f"solana_{MINTS[sym]}")
    return best


def gt_pool_base_is(sym: str, pool: str) -> bool:
    """Whether the stablecoin is the pool's base token (GeckoTerminal's pool record)."""
    for _ in range(6):
        d = httpx.get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}", timeout=30)
        time.sleep(4)
        if d.status_code == 200:
            return d.json()["data"]["relationships"]["base_token"]["data"]["id"] == f"solana_{MINTS[sym]}"
        time.sleep(10)                  # GeckoTerminal's 30-a-minute limit
    raise RuntimeError("GeckoTerminal unavailable")


def gt_download(sym: str) -> Path:
    """The pool's hourly candles for the last 180 days (the free API's limit), the stablecoin's price in USDC."""
    GT_DIR.mkdir(parents=True, exist_ok=True)
    f = GT_DIR / f"{sym}_USDC_1h.json"
    if f.exists():
        return f
    addr, liq, base_is_coin = gt_pool(sym)
    time.sleep(3)
    c = httpx.Client(timeout=30)
    rows, before = {}, int(time.time())
    for _ in range(6):
        r = c.get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{addr}/ohlcv/hour",
                  params={"aggregate": 1, "limit": 1000, "currency": "token", "before_timestamp": before,
                          "token": "base" if base_is_coin else "quote"})
        time.sleep(3)
        if r.status_code != 200:
            print(sym, r.status_code, r.text[:200])
            break
        lst = r.json()["data"]["attributes"]["ohlcv_list"]
        if not lst:
            break
        for t, o_, h_, l_, c_, v_ in lst:
            rows[t] = (t, o_, c_, v_)
        before = min(rows) - 1
    f.write_text(json.dumps({"pool": addr, "liq": liq, "rows": [rows[t] for t in sorted(rows)]}))
    return f


F2_START = ts(2026, 11, 2)          # registered in research/BEYOND_MEMECOINS_OCT26.md (F2)
F2_READ = ts(2027, 3, 1)
F2_LAST = ts(2027, 5, 1)
F2_MIN_TRADES = 40
F2_FEES = 0.00005                   # ~0.0002 SOL a round trip on US$1,000 at SOL ~US$100, rounded up


def forward_f2(paths: list[str], now: float | None = None) -> None:
    """Forward test F2, read once (research/BEYOND_MEMECOINS_OCT26.md): a USDC account watching USD1, USDG, PYUSD and
    USDT on Jupiter every minute. ask = the USDC a coin costs (1,000 USDC in), bid = the USDC a coin fetches (1,000
    out), mid = their mean; the reference m = the median of the coin's first mid in each of the previous 168 hours
    (150+ of them needed). Buy the coin at a quote whose ask <= m x (1 - 3 bps), one position at a time across the
    coins, US$1,000; sell at the bid of the first later quote of that coin whose mid >= the m of that moment, or the
    first after 14 days. Net = bid / ask - 1 - fees. Beside it, deciding nothing: the fill at the coin's next quote
    (a minute late).
    """
    rec = []
    for p in paths:
        for line in open(p):
            r = json.loads(line)
            if r.get("k") != "stab" or "out" not in r["buy"] or "out" not in r["sell"]:
                continue
            dec = 9 if r["sym"] == "USDe" else 6
            ask = 1000 / (r["buy"]["out"] / 10 ** dec)
            bid = r["sell"]["out"] / 1e6 / 1000
            rec.append((r["t"], r["sym"], ask, bid))
    rec.sort()
    now = now or time.time()
    by = {}
    for t, sym, ask, bid in rec:
        by.setdefault(sym, []).append((t, ask, bid))
    hourly = {}
    for sym, xs in by.items():
        h = {}
        for t, ask, bid in xs:
            h.setdefault(int(t // 3600), (ask + bid) / 2)
        hourly[sym] = h

    cache: dict = {}

    def ref(sym, t):
        hr = int(t // 3600)
        if (sym, hr) not in cache:
            vals = [hourly[sym][k] for k in range(hr - 168, hr) if k in hourly[sym]]
            cache[(sym, hr)] = float(np.median(vals)) if len(vals) >= 150 else None
        return cache[(sym, hr)]

    def run(late: bool):
        trades, free = [], F2_START
        idx = {sym: {t: i for i, (t, _, _) in enumerate(xs)} for sym, xs in by.items()}
        for t, sym, ask, bid in rec:
            if t < free or t < F2_START or t >= min(now, F2_LAST):
                continue
            m = ref(sym, t)
            if m is None or ask > m * (1 - 0.0003):
                continue
            xs = by[sym]
            i = idx[sym][t] + (1 if late else 0)
            if i >= len(xs):
                break
            t_in, ask_in = xs[i][0], xs[i][1]
            for t2, ask2, bid2 in xs[i + 1:]:
                m2 = ref(sym, t2)
                if (m2 is not None and (ask2 + bid2) / 2 >= m2) or t2 - t_in >= 14 * 86400:
                    trades.append((t_in, bid2 / ask_in - 1 - F2_FEES, sym, (t2 - t_in) / 3600))
                    free = t2
                    break
            else:
                break                     # still open: not counted
        return trades

    tr = run(False)
    # read once (AMENDED OCT 26, registered-test audit bug 3, before any F2 data existed): at the later of Mar 1 and
    # the 40th trade's close, or May 1; a later run reads the same trades, never the ones closed after that moment
    closes = [x[0] + x[3] * 3600 for x in tr]
    read_at = min(F2_LAST, max(F2_READ, closes[F2_MIN_TRADES - 1])) if len(closes) >= F2_MIN_TRADES else F2_LAST
    upto = min(now, read_at)
    if now >= read_at:
        tr = [x for x, c in zip(tr, closes) if c <= read_at]
    print(f"F2: {len(rec)} quotes, {len(by)} coins; {len(tr)} closed trades from 2026-11-02 to "
          f"{datetime.fromtimestamp(upto, timezone.utc):%Y-%m-%d %H:%M} UTC")
    ready = (len(tr) >= F2_MIN_TRADES and now >= F2_READ) or now >= F2_LAST
    if not tr:
        print("   no trades yet")
        return
    if not ready:
        print(f"   NOT READ: the registered read is at the later of 2027-03-01 and {F2_MIN_TRADES} trades (or "
              f"2027-05-01 regardless); only the trade count is shown before then")
        return
    tt = np.array([x[0] for x in tr])
    nn = np.array([x[1] for x in tr])
    ci = week_ci(tt, nn)
    verdict = "EDGE" if ci[1] > 0 and len(tr) >= F2_MIN_TRADES else "NO EDGE"
    print(f"   net {ci_str(ci, 1e4, ' bps')} a trade -> {verdict}; by coin "
          f"{dict((s, sum(1 for x in tr if x[2] == s)) for s in by)}; "
          f"median hold {np.median([x[3] for x in tr]):.1f} h")
    lt = [x for x in run(True) if x[0] + x[3] * 3600 <= upto]
    if lt:
        print(f"   deciding nothing: filled at the next minute's quote, {len(lt)} trades, "
              f"{ci_str(week_ci([x[0] for x in lt], [x[1] for x in lt]), 1e4, ' bps')}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--solana", action="store_true")
    ap.add_argument("--sweeps", help="a research/beyond_recorder.py file: Jupiter quotes for 7 stablecoins")
    ap.add_argument("--forward", nargs="+", help="forward test F2: research/beyond_recorder.py --stables files")
    a = ap.parse_args()
    if a.download:
        download_spot("USDCUSDT", "1h", (2018, 12), (2026, 9))
        return
    if a.forward:
        forward_f2(a.forward)
        return
    if a.sweeps:
        # what Jupiter actually quoted at US$1,000 each way, every 20 minutes (research/beyond_recorder.py)
        rows = [json.loads(x) for x in open(a.sweeps)]
        sw = [r for r in rows if r["k"] == "sweep"]
        print(f"{len(sw)} sweeps {datetime.fromtimestamp(sw[0]['t'], timezone.utc):%H:%M} to "
              f"{datetime.fromtimestamp(sw[-1]['t'], timezone.utc):%H:%M} UTC; price of each coin in USDC at US$1,000:")
        for name in sw[0]["stable"]:
            buy, sell, spread = [], [], []
            for s in sw:
                q = s["stable"][name]
                b, x = q["buy1000"], q["sell1000"]
                if "out" in b and "out" in x:
                    pb = b["in"] / b["out"]                   # USDC paid a coin (same decimals: 6/6; USDe 6/9)
                    px = x["out"] / x["in"]                   # USDC received a coin
                    if name == "USDe":
                        pb, px = pb * 1e3, px * 1e3
                    buy.append(pb)
                    sell.append(px)
                    spread.append(pb / px - 1)
            if buy:
                mid = [(u + v) / 2 for u, v in zip(buy, sell)]
                print(f"   {name:6s} {len(buy):2d} sweeps: mid - 1 in bps min {(min(mid) - 1) * 1e4:+.1f}, median "
                      f"{(np.median(mid) - 1) * 1e4:+.1f}, max {(max(mid) - 1) * 1e4:+.1f}; round trip (buy, sell) "
                      f"median {np.median(spread) * 1e4:.2f} bps, max {max(spread) * 1e4:.2f}")
        # do the pool candles the --solana check priced on agree with Jupiter's quotes at the same hours?
        c = httpx.Client(timeout=30)
        for sym in MINTS:
            f = GT_DIR / f"{sym}_USDC_1h.json"
            if not f.exists():
                continue
            pool = json.loads(f.read_text())["pool"]
            r = None
            for _ in range(4):
                r = c.get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/hour",
                          params={"aggregate": 1, "limit": 24, "currency": "token",
                                  "token": "base" if gt_pool_base_is(sym, pool) else "quote"})
                time.sleep(4)
                if r.status_code == 200:
                    break
            if r is None or r.status_code != 200:
                print(f"   {sym}: GeckoTerminal unavailable")
                continue
            candles = {int(x[0]): x for x in r.json()["data"]["attributes"]["ohlcv_list"]}
            diffs = []
            for s in sw:
                q = s["stable"][sym]
                if "out" not in q["buy1000"] or "out" not in q["sell1000"]:
                    continue
                mid = (q["buy1000"]["in"] / q["buy1000"]["out"] + q["sell1000"]["out"] / q["sell1000"]["in"]) / 2
                hr = int(s["t"] // 3600 * 3600)
                if hr in candles:
                    o_, h_, l_, c_ = candles[hr][1:5]
                    diffs.append((mid - (o_ + c_) / 2) * 1e4)
            if diffs:
                print(f"   {sym}: Jupiter's mid minus the pool candle's (open + close) / 2 in the same hour, bps: "
                      f"median {np.median(diffs):+.2f}, largest gap {max(diffs, key=abs):+.2f} ({len(diffs)} sweeps)")
        return
    series = binance()
    vs = [(i, j, k) for i in range(len(THETAS)) for j in range(len(REFS)) for k in range(len(EXITS))]
    if a.train:
        t, o, c = series[0]
        for y in range(2019, 2027):
            m = (t >= ts(y)) & (t < ts(y + 1))
            if m.any():
                dev = (c[m] - 1) * 1e4
                print(f"   {y}: {m.sum():5d} hours; USDCUSDT - 1 in bps: median {np.median(dev):+.1f}, 5th "
                      f"{np.percentile(dev, 5):+.1f}, 95th {np.percentile(dev, 95):+.1f}, min {dev.min():+.0f}")
        res = []
        print(f"TRAIN (Dec 2018 - Dec 2023), costs {COST * 1e4:.0f} bp a round trip:")
        for v in vs:
            tt, net, side, hold = run(series, v, *TRAIN)
            ci = week_ci(tt, net) if len(tt) else (np.nan,) * 3
            tot = net.sum() if len(tt) else 0
            res.append((tot if len(tt) >= MIN_TRADES else -9, v))
            print(f"   {vname(v):45s} {len(tt):4d} trades, net {ci_str(ci, 1e4, ' bps')}, total "
                  f"{tot * 100:+.2f}% of a stake, median hold {np.median(hold) if len(hold) else 0:.0f} h")
        best = max(res)
        print(f"PICK: {best[1]} = {vname(best[1])}")
        return
    if a.test:
        assert FROZEN is not None, "freeze TRAIN's pick first"
        v = FROZEN
        tt, net, side, hold = run(series, v, *TEST)
        ci = week_ci(tt, net)
        print(f"TEST (Jan 2024 - Sep 2026), frozen {vname(v)}: {len(tt)} trades, won {np.mean(net > 0):.0%}, "
              f"median hold {np.median(hold):.0f} h")
        print(f"   net {ci_str(ci, 1e4, ' bps')} a trade -> {'EDGE' if ci[1] > 0 else 'NO EDGE'}")
        _, ns, _, _ = run(series, v, *TEST, cost=STRESS)
        print(f"   at {STRESS * 1e4:.0f} bps: {ci_str(week_ci(tt, ns), 1e4, ' bps')}")
        cc = concentration(tt, net)
        print(f"   total {cc['total'] * 100:+.2f}% of a stake over {cc['weeks']} weeks with trades; best 5 weeks' "
              f"share {cc['share_top']:.0%}; without them {cc['mean_without_top'] * 1e4:+.2f} bps a trade")
        print(f"   at US$1,000: {net.sum() * 1000 / 33:+.2f} US$ a month ({len(tt) / 33:.1f} trades a month)")
        for y in (2024, 2025, 2026):
            m = (tt >= ts(y)) & (tt < ts(y + 1))
            if m.any():
                print(f"   {y}: {m.sum()} trades, {ci_str(week_ci(tt[m], net[m]), 1e4, ' bps')}")
        return
    if a.solana:
        assert FROZEN is not None
        v = FROZEN
        print(f"SOLANA-NATIVE stablecoins against USDC, the frozen {vname(v)}, GeckoTerminal hourly candles "
              f"(the last 180 days), deciding nothing:")
        for sym in MINTS:
            f = gt_download(sym)
            d = json.loads(f.read_text())
            rows = np.array(d["rows"])
            t, o, c = rows[:, 0], rows[:, 1], rows[:, 2]
            dev = (c - 1) * 1e4
            # here p = the coin's price in USDC; the rule's arithmetic is the same with the coin in USDT's place
            out = simulate(t, o, c, THETAS[v[0]], v[1], v[2], 0, 1e12)
            tt = np.array([r[0] for r in out])
            net = np.array([r[1] for r in out])
            print(f"   {sym}/USDC pool {d['pool'][:8]}.. (US${d['liq']:,.0f}), {len(t)} hours from "
                  f"{datetime.fromtimestamp(t[0], timezone.utc):%Y-%m-%d}; price - 1 in bps: 5th "
                  f"{np.percentile(dev, 5):+.1f}, median {np.median(dev):+.1f}, 95th {np.percentile(dev, 95):+.1f}")
            if len(tt):
                print(f"      {len(tt)} trades, net {ci_str(week_ci(tt, net), 1e4, ' bps')}, total "
                      f"{net.sum() * 100:+.2f}% of a stake")
                # could US$1,000 have been filled there? the pool's volume in the entry hour; the hold; the weeks
                vol = rows[:, 3]
                pos = {int(x): i for i, x in enumerate(t)}
                ent = np.array([pos[int(x)] for x in tt])
                big = vol[ent] >= 1000
                hold = np.array([r[3] for r in out])
                cc = concentration(tt, net)
                months = (t[-1] - t[0]) / (30 * 86400)
                late = simulate(t, o, c, THETAS[v[0]], v[1], v[2], 0, 1e12, late=1)
                lt, ln = np.array([r[0] for r in late]), np.array([r[1] for r in late])
                print(f"      an hour late (in and out at the next hour's close): {len(lt)} trades, "
                      f"{ci_str(week_ci(lt, ln), 1e4, ' bps') if len(lt) > 2 else 'too few'}")
                print(f"      entry hours with US$1,000+ of pool volume: {big.sum()} of {len(tt)}, "
                      f"{ci_str(week_ci(tt[big], net[big]), 1e4, ' bps') if big.sum() > 2 else 'too few'}; median hold "
                      f"{np.median(hold):.0f} h; best 5 of {cc['weeks']} weeks {cc['share_top']:.0%} of the total; "
                      f"US$1,000: {net[big].sum() * 1000 / months:+.2f} US$ a month on the US$1,000+ hours")
            else:
                print("      no trades")


if __name__ == "__main__":
    main()
